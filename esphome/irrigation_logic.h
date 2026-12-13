// Irrigation run and safety logic for the pump-room controller.
//
// Plain C++ with no ESPHome dependencies, so it compiles and is tested on
// the Mac (tests/test_irrigation_logic.py). irrigation.yaml gathers the
// inputs every tick, calls Controller::step() and applies the outputs.
// Rules: docs/superpowers/specs/2026-12-12-drip-irrigation-design.md §6.
#pragma once

#include <array>
#include <cmath>
#include <cstdint>
#include <string>
#include <vector>

namespace irr {

constexpr int NZ = 6;

enum class State : uint8_t { IDLE, OPENING, PRESTART, RUNNING, STOPPING, WAIT_GRID };

inline const char *state_name(State s) {
  switch (s) {
    case State::IDLE: return "idle";
    case State::OPENING: return "opening valves";
    case State::PRESTART: return "starting pump";
    case State::RUNNING: return "running";
    case State::STOPPING: return "stopping";
    case State::WAIT_GRID: return "waiting for grid";
  }
  return "?";
}

struct Settings {
  bool pressure_checks = true;  // false only on the bench, before the analog module is fitted
  int max_zones = 1;            // zones open at once, 1..3
  std::array<float, NZ> zone_flow_m3h{};  // commissioning baseline per zone; 0 = unknown
  float p_max_bar = 3.2f;       // overpressure trip on P2
  float p2_low_bar = 0.5f;      // burst: P2 below this ...
  float burst_factor = 1.3f;    // ... while flow above this times expected
  float start_min_frac = 0.5f;  // start check: flow at least this times expected
  uint32_t open_gap_ms = 1000;
  uint32_t prestart_ms = 3000;
  uint32_t close_delay_ms = 5000;
  uint32_t start_check_ms = 30000;
  uint32_t no_flow_ms = 20000;
  uint32_t overpressure_ms = 5000;
  uint32_t burst_ms = 30000;
  uint32_t feedback_ms = 10000;
  uint32_t rs485_timeout_ms = 10000;
  uint32_t resume_delay_ms = 180000;
  bool auto_resume = true;      // false while the dashboard's auto-run block is on
};

struct Inputs {
  uint32_t now_ms = 0;
  bool grid_ok = false;
  bool auto_sel = false;
  bool pump_running = false;
  bool tripped = false;
  float p1_ua = NAN;            // raw loop current from the analog module
  float p2_ua = NAN;
  uint32_t last_ai_ms = 0;      // time of the last successful module read
  float flow_m3h = 0.0f;
  uint32_t last_pulse_ms = 0;
  float total_l = 0.0f;         // water meter running total
  float tank_kg = NAN;          // NAN unless the scale is wired to this board
  bool in_window = true;        // allowed time window, computed from the clock
};

struct Outputs {
  bool pump = false;
  std::array<bool, NZ> zone{};
  bool fert = false;
};

// 4-20 mA on 0-10 bar.
inline float ua_to_bar(float ua) { return (ua - 4000.0f) * 10.0f / 16000.0f; }
inline bool loop_ok(float ua) { return !std::isnan(ua) && ua >= 3500.0f && ua <= 20500.0f; }

class Controller {
 public:
  Settings s;

  // Queue a run: litres per zone, 0 for zones not wanted. Rejected while a
  // fault is latched, when AUTO is not selected, or when nothing is asked.
  bool run(const std::array<float, NZ> &litres, const Inputs &in) {
    if (!fault_.empty()) return reject("fault latched: clear it first");
    if (!in.auto_sel) return reject("selector is not in AUTO");
    bool any = false;
    for (int z = 0; z < NZ; z++) {
      if (litres[z] < 0) return reject("negative litres");
      owed_[z] += litres[z];
      any |= litres[z] > 0;
    }
    if (!any) return reject("no litres requested");
    if (state_ == State::IDLE) begin_group(in);
    return true;
  }

  void stop_all(const Inputs &in) {
    for (auto &o : owed_) o = 0;
    if (state_ == State::WAIT_GRID) { enter(State::IDLE, in.now_ms); return; }
    if (state_ != State::IDLE && state_ != State::STOPPING) begin_stop(in.now_ms);
    event("stopped by command");
  }

  // Fertigation: only into a running zone with normal flow. Closes at the
  // weight target (scale on this board) or the time cap, whichever first.
  bool dose(float kg, uint32_t max_s, const Inputs &in) {
    if (state_ != State::RUNNING || !start_ok_) return reject("dose needs a running zone with normal flow");
    if (kg <= 0 || max_s == 0) return reject("dose needs kg > 0 and a time cap");
    dose_on_ = true;
    dose_kg_ = kg;
    dose_start_kg_ = in.tank_kg;
    dose_until_ = in.now_ms + max_s * 1000u;
    event("fertigation started");
    return true;
  }

  void stop_dose() {
    if (dose_on_) event("fertigation stopped");
    dose_on_ = false;
  }

  void clear_fault() { fault_.clear(); }

  Outputs step(const Inputs &in) {
    const uint32_t now = in.now_ms;
    track_flow(in);

    if (state_ != State::IDLE && state_ != State::STOPPING && state_ != State::WAIT_GRID) {
      check_faults(in);
    }

    switch (state_) {
      case State::IDLE:
        break;

      case State::OPENING:
        if (!in.grid_ok) { pause_for_grid(now); break; }
        if (opened_ < static_cast<int>(group_.size()) && now - t_ >= s.open_gap_ms * (opened_ == 0 ? 0 : 1)) {
          valve_[group_[opened_]] = true;
          opened_++;
          t_ = now;
        }
        if (opened_ == static_cast<int>(group_.size()) && now - t_ >= s.prestart_ms) {
          pump_ = true;
          pump_on_at_ = now;
          start_ok_ = false;
          enter(State::PRESTART, now);
        }
        break;

      case State::PRESTART:
      case State::RUNNING:
        if (!in.grid_ok) { pause_for_grid(now); break; }
        if (state_ == State::PRESTART && now - pump_on_at_ >= s.start_check_ms) {
          if (!start_check(in)) break;
          start_ok_ = true;
          enter(State::RUNNING, now);
          event("zones running: " + group_text());
        }
        close_finished_zones(now);
        break;

      case State::STOPPING:
        if (now - t_ >= s.close_delay_ms) {
          for (auto &v : valve_) v = false;
          group_.clear();
          bool more = false;
          for (auto o : owed_) more |= o > 0.5f;
          if (!fault_.empty() || !more) {
            paused_ = false;
            enter(State::IDLE, now);
            if (fault_.empty()) event("all zones done");
          } else if (paused_ || !in.grid_ok) {
            // A grid cut always waits out the resume delay, even if the grid
            // came back while the valves were closing.
            paused_ = false;
            grid_since_ = 0;
            enter(State::WAIT_GRID, now);
          } else {
            begin_group(in);
          }
        }
        break;

      case State::WAIT_GRID:
        if (!in.grid_ok) { grid_since_ = 0; break; }
        if (grid_since_ == 0) grid_since_ = now ? now : 1;
        if (now - grid_since_ >= s.resume_delay_ms && s.auto_resume && in.in_window && in.auto_sel &&
            fault_.empty()) {
          event("grid stable, resuming");
          begin_group(in);
        }
        break;
    }

    // Fertigation stays open only inside a healthy running zone.
    if (dose_on_) {
      bool done = now - dose_until_ < 0x80000000u;  // reached the time cap
      if (!std::isnan(dose_start_kg_) && !std::isnan(in.tank_kg) && dose_start_kg_ - in.tank_kg >= dose_kg_) {
        event("fertigation target weight reached");
        done = true;
      } else if (done) {
        event("fertigation time cap reached");
      }
      if (done || state_ != State::RUNNING) dose_on_ = false;
    }

    Outputs out;
    out.pump = pump_;
    out.zone = valve_;
    out.fert = dose_on_ && pump_ && state_ == State::RUNNING;
    return out;
  }

  // Run each zone once a day for a fixed volume when HA has been gone 24 h.
  // day: any number that changes once a day (from the RTC); -1 if unknown.
  void maybe_fallback(const Inputs &in, uint32_t ha_last_seen_ms, int day,
                      const std::array<float, NZ> &litres, bool enabled) {
    if (!enabled || day < 0 || day == fallback_day_) return;
    if (in.now_ms - ha_last_seen_ms < 24u * 3600u * 1000u) return;
    if (!in.in_window || state_ != State::IDLE || !fault_.empty()) return;
    fallback_day_ = day;
    event("Home Assistant unseen for 24 h: running fallback schedule");
    run(litres, in);
  }

  State state() const { return state_; }
  const std::string &fault() const { return fault_; }
  const std::string &last_error() const { return error_; }
  const std::array<float, NZ> &owed() const { return owed_; }
  bool dosing() const { return dose_on_; }
  std::string take_events() {
    std::string all;
    for (auto &e : events_) { if (!all.empty()) all += "; "; all += e; }
    events_.clear();
    return all;
  }

 private:
  State state_ = State::IDLE;
  uint32_t t_ = 0;
  std::array<float, NZ> owed_{};
  std::array<bool, NZ> valve_{};
  std::vector<int> group_;
  int opened_ = 0;
  bool pump_ = false;
  uint32_t pump_on_at_ = 0;
  bool start_ok_ = false;
  std::string fault_, error_;
  std::vector<std::string> events_;
  float last_total_ = NAN;
  uint32_t over_since_ = 0, burst_since_ = 0, fb_since_ = 0, grid_since_ = 0;
  bool dose_on_ = false;
  float dose_kg_ = 0, dose_start_kg_ = NAN;
  uint32_t dose_until_ = 0;
  int fallback_day_ = -1;
  bool paused_ = false;

  bool reject(const std::string &why) { error_ = why; return false; }
  void event(const std::string &e) { events_.push_back(e); }
  void enter(State st, uint32_t now) { state_ = st; t_ = now; }

  float expected_flow() const {
    float f = 0;
    for (int z : group_) if (valve_[z]) f += s.zone_flow_m3h[z];
    return f;
  }

  std::string group_text() const {
    std::string t;
    for (int z : group_) { if (!t.empty()) t += ", "; t += std::to_string(z + 1); }
    return t;
  }

  void begin_group(const Inputs &in) {
    group_.clear();
    int limit = s.max_zones < 1 ? 1 : (s.max_zones > 3 ? 3 : s.max_zones);
    for (int z = 0; z < NZ && static_cast<int>(group_.size()) < limit; z++)
      if (owed_[z] > 0.5f) group_.push_back(z);
    if (group_.empty()) { enter(State::IDLE, in.now_ms); return; }
    if (!in.grid_ok) { enter(State::WAIT_GRID, in.now_ms); grid_since_ = 0; return; }
    opened_ = 0;
    over_since_ = burst_since_ = fb_since_ = 0;
    enter(State::OPENING, in.now_ms);
  }

  void begin_stop(uint32_t now) {
    pump_ = false;
    dose_on_ = false;
    enter(State::STOPPING, now);
  }

  void pause_for_grid(uint32_t now) {
    event("grid lost: paused, water owed kept");
    paused_ = true;
    begin_stop(now);
    // STOPPING closes the valves after the delay, then goes to WAIT_GRID.
  }

  void trip(const std::string &why, uint32_t now) {
    if (!fault_.empty()) return;
    fault_ = why;
    for (auto &o : owed_) o = 0;
    event("FAULT: " + why);
    begin_stop(now);
  }

  // Split metered litres across the open zones by their expected flow
  // (equally when unknown).
  void track_flow(const Inputs &in) {
    if (std::isnan(last_total_)) { last_total_ = in.total_l; return; }
    float delta = in.total_l - last_total_;
    last_total_ = in.total_l;
    if (delta <= 0 || !pump_) return;
    float weight_sum = 0;
    int open_n = 0;
    for (int z : group_) if (valve_[z]) { weight_sum += s.zone_flow_m3h[z]; open_n++; }
    if (open_n == 0) return;
    for (int z : group_) {
      if (!valve_[z]) continue;
      float share = weight_sum > 0 ? s.zone_flow_m3h[z] / weight_sum : 1.0f / open_n;
      owed_[z] -= delta * share;
      if (owed_[z] < 0) owed_[z] = 0;
    }
  }

  // A zone that has had its water closes; the last one stops the pump first.
  void close_finished_zones(uint32_t now) {
    int still_open = 0;
    for (int z : group_) if (valve_[z] && owed_[z] > 0.5f) still_open++;
    if (still_open == 0) { begin_stop(now); return; }
    for (int z : group_) if (valve_[z] && owed_[z] <= 0.5f) valve_[z] = false;
  }

  bool start_check(const Inputs &in) {
    float exp = expected_flow();
    bool flow_ok = exp > 0 ? in.flow_m3h >= s.start_min_frac * exp : in.last_pulse_ms - pump_on_at_ < 0x80000000u;
    if (!flow_ok) { trip("no flow after pump start", in.now_ms); return false; }
    return true;
  }

  void check_faults(const Inputs &in) {
    const uint32_t now = in.now_ms;
    if (!in.auto_sel) return trip("selector left AUTO during a run", now);
    if (in.tripped) return trip("overload or E-STOP tripped", now);

    if (s.pressure_checks) {
      if (now - in.last_ai_ms > s.rs485_timeout_ms) return trip("no reply from the analog module (RS485)", now);
      if (!loop_ok(in.p1_ua)) return trip("pressure sensor P1 fault (wire or sensor)", now);
      if (!loop_ok(in.p2_ua)) return trip("pressure sensor P2 fault (wire or sensor)", now);
      float p2 = ua_to_bar(in.p2_ua);
      if (pump_ && p2 > s.p_max_bar) {
        if (over_since_ == 0) over_since_ = now ? now : 1;
        if (now - over_since_ >= s.overpressure_ms) return trip("overpressure on P2", now);
      } else {
        over_since_ = 0;
      }
      float exp = expected_flow();
      if (state_ == State::RUNNING && exp > 0 && in.flow_m3h > s.burst_factor * exp && p2 < s.p2_low_bar) {
        if (burst_since_ == 0) burst_since_ = now ? now : 1;
        if (now - burst_since_ >= s.burst_ms) return trip("burst: high flow with low pressure", now);
      } else {
        burst_since_ = 0;
      }
    }

    if (pump_ != in.pump_running) {
      if (fb_since_ == 0) fb_since_ = now ? now : 1;
      if (now - fb_since_ >= s.feedback_ms)
        return trip(pump_ ? "pump commanded but not running" : "pump running without command", now);
    } else {
      fb_since_ = 0;
    }

    if (state_ == State::RUNNING) {
      uint32_t since = in.last_pulse_ms;
      if (pump_on_at_ - since < 0x80000000u) since = pump_on_at_;  // no pulse yet since start
      if (now - since > s.no_flow_ms) return trip("no flow while running", now);
    }
  }
};

}  // namespace irr

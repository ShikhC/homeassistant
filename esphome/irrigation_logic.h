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
constexpr int NSUB = 2;             // a (road-side / SE for Z1) and b (far half / NW for Z1)
constexpr int NVALVES = NZ * NSUB;  // 12 subzone valves: 0=Z1a, 1=Z1b, ..., 10=Z6a, 11=Z6b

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

// Fault codes, shared with the pump-room screen (numbers travel over the LAN).
enum Fault : uint8_t {
  F_NONE = 0,
  F_NOT_AUTO,
  F_TRIPPED,
  F_RS485,
  F_P1,
  F_P2,
  F_OVERPRESSURE,
  F_BURST,
  F_PUMP_NOT_RUNNING,
  F_PUMP_UNCOMMANDED,
  F_NO_FLOW_START,
  F_NO_FLOW_RUNNING,
  F_COUNT
};

inline const char *fault_text(int f) {
  switch (f) {
    case F_NONE: return "";
    case F_NOT_AUTO: return "selector left AUTO during a run";
    case F_TRIPPED: return "overload or E-STOP tripped";
    case F_RS485: return "no reply from the analog module (RS485)";
    case F_P1: return "pressure sensor P1 fault (wire or sensor)";
    case F_P2: return "pressure sensor P2 fault (wire or sensor)";
    case F_OVERPRESSURE: return "overpressure on P2";
    case F_BURST: return "burst: high flow with low pressure";
    case F_PUMP_NOT_RUNNING: return "pump commanded but not running";
    case F_PUMP_UNCOMMANDED: return "pump running without command";
    case F_NO_FLOW_START: return "no flow after pump start";
    case F_NO_FLOW_RUNNING: return "no flow while running";
  }
  return "unknown fault";
}

// Short "what to check" line for the screen; the phone has the detail.
inline const char *fault_help(int f) {
  switch (f) {
    case F_NOT_AUTO: return "Selector was moved. Put it back to AUTO.";
    case F_TRIPPED: return "Check E-STOP and the overload relay.";
    case F_RS485: return "Check the analog module power and A/B wires.";
    case F_P1:
    case F_P2: return "Check the pressure sensor cable.";
    case F_OVERPRESSURE: return "Check zone valves open, lines not blocked.";
    case F_BURST: return "Walk the zone: look for a burst pipe.";
    case F_PUMP_NOT_RUNNING: return "Check kill switch, contactor, starter.";
    case F_PUMP_UNCOMMANDED: return "Pump runs on its own: check the starter.";
    case F_NO_FLOW_START:
    case F_NO_FLOW_RUNNING: return "Check valves, borewell water, meter cable.";
  }
  return "";
}

// Manual runs from the screen use these presets (litres).
constexpr std::array<float, 4> LITRE_PRESETS = {500, 1000, 2000, 5000};

// A screen command travels as one number: seq*1000 + op*100 + zone*10 + preset.
// seq (0..9999) changes on every press so repeats still register.
enum ScreenOp : uint8_t { OP_NONE = 0, OP_STOP_ALL = 1, OP_RUN = 2 };
struct ScreenCmd {
  int seq = 0, op = OP_NONE, zone = 0, preset = 0;
};
inline float encode_cmd(int seq, int op, int zone, int preset) {
  return static_cast<float>((seq % 10000) * 1000 + op * 100 + zone * 10 + preset);
}
inline ScreenCmd decode_cmd(float v) {
  ScreenCmd c;
  if (std::isnan(v) || v < 0) return c;
  long n = std::lround(v);
  c.seq = static_cast<int>(n / 1000);
  c.op = static_cast<int>((n / 100) % 10);
  c.zone = static_cast<int>((n / 10) % 10);
  c.preset = static_cast<int>(n % 10);
  return c;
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
  std::array<bool, NZ> zone{};          // true if either a or b subzone of zone is open
  std::array<bool, NVALVES> subzone{};  // 12 individual valves: [Z1a, Z1b, Z2a, Z2b, ..., Z6a, Z6b]
  bool fert = false;
};

// 4-20 mA on 0-10 bar.
inline float ua_to_bar(float ua) { return (ua - 4000.0f) * 10.0f / 16000.0f; }
inline bool loop_ok(float ua) { return !std::isnan(ua) && ua >= 3500.0f && ua <= 20500.0f; }

class Controller {
 public:
  Settings s;

  // Queue a whole-zone run: litres per zone (0..5), split equally across subzones a and b.
  // Rejected while a fault is latched, when AUTO is not selected, or when nothing is asked.
  bool run(const std::array<float, NZ> &litres, const Inputs &in) {
    std::array<float, NVALVES> sub{};
    for (int z = 0; z < NZ; z++) {
      if (litres[z] < 0) return reject("negative litres");
      sub[z * NSUB] = litres[z] * 0.5f;
      sub[z * NSUB + 1] = litres[z] * 0.5f;
    }
    return run_subzones(sub, in);
  }

  // Queue a per-subzone run: 12 litres values [Z1a, Z1b, Z2a, Z2b, ..., Z6a, Z6b].
  bool run_subzones(const std::array<float, NVALVES> &litres_12, const Inputs &in) {
    if (!fault_.empty()) return reject("fault latched: clear it first");
    if (!in.auto_sel) return reject("selector is not in AUTO");
    bool any = false;
    for (int v = 0; v < NVALVES; v++) {
      if (litres_12[v] < 0) return reject("negative litres");
      any |= litres_12[v] > 0;
    }
    if (!any) return reject("no litres requested");
    for (int v = 0; v < NVALVES; v++) owed_v_[v] += litres_12[v];
    if (state_ == State::IDLE) begin_group(in);
    return true;
  }

  // Queue a single zone with subzone mask: 1 = a only, 2 = b only, 3 = both (split 50/50).
  bool run_subzone(int zone_1_to_6, int sub_mask, float litres, const Inputs &in) {
    if (zone_1_to_6 < 1 || zone_1_to_6 > NZ) return reject("zone must be 1-6");
    if (sub_mask < 1 || sub_mask > 3) return reject("subzone mask must be 1 (a), 2 (b), or 3 (both)");
    if (litres <= 0) return reject("no litres requested");
    std::array<float, NVALVES> sub{};
    int base = (zone_1_to_6 - 1) * NSUB;
    if (sub_mask == 1) sub[base] = litres;
    else if (sub_mask == 2) sub[base + 1] = litres;
    else { sub[base] = litres * 0.5f; sub[base + 1] = litres * 0.5f; }
    return run_subzones(sub, in);
  }

  void stop_all(const Inputs &in) {
    for (auto &o : owed_v_) o = 0;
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

  void clear_fault() { fault_.clear(); fault_code_ = F_NONE; }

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
          const auto &slot = group_[opened_];
          if (slot.mask & 1) valve_v_[slot.z * NSUB] = true;
          if (slot.mask & 2) valve_v_[slot.z * NSUB + 1] = true;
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
          for (auto &v : valve_v_) v = false;
          group_.clear();
          bool more = false;
          for (auto o : owed_v_) more |= o > 0.5f;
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
    out.subzone = valve_v_;
    for (int z = 0; z < NZ; z++) {
      out.zone[z] = valve_v_[z * NSUB] || valve_v_[z * NSUB + 1];
    }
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
  int fault_code() const { return fault_code_; }
  const std::string &last_error() const { return error_; }
  std::array<float, NZ> owed() const {
    std::array<float, NZ> totals{};
    for (int z = 0; z < NZ; z++) totals[z] = owed_v_[z * NSUB] + owed_v_[z * NSUB + 1];
    return totals;
  }
  const std::array<float, NVALVES> &owed_subzones() const { return owed_v_; }
  bool dosing() const { return dose_on_; }
  float dose_target_kg() const { return dose_on_ ? dose_kg_ : NAN; }
  float dose_start_kg() const { return dose_on_ ? dose_start_kg_ : NAN; }
  std::string take_events() {
    std::string all;
    for (auto &e : events_) { if (!all.empty()) all += "; "; all += e; }
    events_.clear();
    return all;
  }

 private:
  struct GroupSlot {
    int z = 0;      // 0..5
    int mask = 0;   // bit 0 = a, bit 1 = b
  };

  State state_ = State::IDLE;
  uint32_t t_ = 0;
  std::array<float, NVALVES> owed_v_{};
  std::array<bool, NVALVES> valve_v_{};
  std::vector<GroupSlot> group_;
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
  int fault_code_ = F_NONE;

  bool reject(const std::string &why) { error_ = why; return false; }
  void event(const std::string &e) { events_.push_back(e); }
  void enter(State st, uint32_t now) { state_ = st; t_ = now; }

  // Subzone expected flow is half the zone's commissioned flow (spec §5.4).
  float subzone_flow(int v) const { return s.zone_flow_m3h[v / NSUB] * 0.5f; }

  float expected_flow() const {
    float f = 0;
    for (int v = 0; v < NVALVES; v++) if (valve_v_[v]) f += subzone_flow(v);
    return f;
  }

  std::string group_text() const {
    std::string t;
    for (const auto &slot : group_) {
      if (!t.empty()) t += ", ";
      t += std::to_string(slot.z + 1);
      if (slot.mask == 1) t += "a";
      else if (slot.mask == 2) t += "b";
    }
    return t;
  }

  void begin_group(const Inputs &in) {
    group_.clear();
    // Up to max_zones*2 subzone valves open at once (spec §5.4: 2 whole zones = 4 valves).
    int max_valves = (s.max_zones < 1 ? 1 : (s.max_zones > 3 ? 3 : s.max_zones)) * NSUB;
    int used_valves = 0;
    for (int z = 0; z < NZ && used_valves < max_valves; z++) {
      bool want_a = owed_v_[z * NSUB] > 0.5f;
      bool want_b = owed_v_[z * NSUB + 1] > 0.5f;
      int mask = 0;
      if (want_a && used_valves < max_valves) { mask |= 1; used_valves++; }
      if (want_b && used_valves < max_valves) { mask |= 2; used_valves++; }
      if (mask) group_.push_back({z, mask});
    }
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

  void trip(Fault code, uint32_t now) {
    if (!fault_.empty()) return;
    fault_code_ = code;
    fault_ = fault_text(code);
    const std::string why = fault_;
    for (auto &o : owed_v_) o = 0;
    event("FAULT: " + why);
    begin_stop(now);
  }

  // Split metered litres across open subzone valves by their expected flow
  // (equally when unknown).
  void track_flow(const Inputs &in) {
    if (std::isnan(last_total_)) { last_total_ = in.total_l; return; }
    float delta = in.total_l - last_total_;
    last_total_ = in.total_l;
    if (delta <= 0 || !pump_) return;
    float weight_sum = 0;
    int open_n = 0;
    for (int v = 0; v < NVALVES; v++) if (valve_v_[v]) { weight_sum += subzone_flow(v); open_n++; }
    if (open_n == 0) return;
    for (int v = 0; v < NVALVES; v++) {
      if (!valve_v_[v]) continue;
      float share = weight_sum > 0 ? subzone_flow(v) / weight_sum : 1.0f / open_n;
      owed_v_[v] -= delta * share;
      if (owed_v_[v] < 0) owed_v_[v] = 0;
    }
  }

  // A subzone valve that has had its water closes; the last one stops the pump first.
  void close_finished_zones(uint32_t now) {
    int still_open = 0;
    for (int v = 0; v < NVALVES; v++) if (valve_v_[v] && owed_v_[v] > 0.5f) still_open++;
    if (still_open == 0) { begin_stop(now); return; }
    for (int v = 0; v < NVALVES; v++) if (valve_v_[v] && owed_v_[v] <= 0.5f) valve_v_[v] = false;
  }

  bool start_check(const Inputs &in) {
    float exp = expected_flow();
    bool flow_ok = exp > 0 ? in.flow_m3h >= s.start_min_frac * exp : in.last_pulse_ms - pump_on_at_ < 0x80000000u;
    if (!flow_ok) { trip(F_NO_FLOW_START, in.now_ms); return false; }
    return true;
  }

  void check_faults(const Inputs &in) {
    const uint32_t now = in.now_ms;
    if (!in.auto_sel) return trip(F_NOT_AUTO, now);
    if (in.tripped) return trip(F_TRIPPED, now);

    if (s.pressure_checks) {
      if (now - in.last_ai_ms > s.rs485_timeout_ms) return trip(F_RS485, now);
      if (!loop_ok(in.p1_ua)) return trip(F_P1, now);
      if (!loop_ok(in.p2_ua)) return trip(F_P2, now);
      float p2 = ua_to_bar(in.p2_ua);
      if (pump_ && p2 > s.p_max_bar) {
        if (over_since_ == 0) over_since_ = now ? now : 1;
        if (now - over_since_ >= s.overpressure_ms) return trip(F_OVERPRESSURE, now);
      } else {
        over_since_ = 0;
      }
      float exp = expected_flow();
      if (state_ == State::RUNNING && exp > 0 && in.flow_m3h > s.burst_factor * exp && p2 < s.p2_low_bar) {
        if (burst_since_ == 0) burst_since_ = now ? now : 1;
        if (now - burst_since_ >= s.burst_ms) return trip(F_BURST, now);
      } else {
        burst_since_ = 0;
      }
    }

    if (pump_ != in.pump_running) {
      if (fb_since_ == 0) fb_since_ = now ? now : 1;
      if (now - fb_since_ >= s.feedback_ms)
        return trip(pump_ ? F_PUMP_NOT_RUNNING : F_PUMP_UNCOMMANDED, now);
    } else {
      fb_since_ = 0;
    }

    if (state_ == State::RUNNING) {
      uint32_t since = in.last_pulse_ms;
      if (pump_on_at_ - since < 0x80000000u) since = pump_on_at_;  // no pulse yet since start
      if (now - since > s.no_flow_ms) return trip(F_NO_FLOW_RUNNING, now);
    }
  }
};

// The one controller and its latest inputs, for the ESPHome glue. Kept here
// rather than as ESPHome globals because ESPHome declares globals before it
// includes this header.
inline Controller &controller() {
  static Controller c;
  return c;
}
inline Inputs &last_inputs() {
  static Inputs in;
  return in;
}

}  // namespace irr

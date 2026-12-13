// Host-side tests for irrigation_logic.h. Built and run by
// tests/test_irrigation_logic.py; exits non-zero on the first failure.
#include "../irrigation_logic.h"

#include <cstdio>
#include <cstdlib>

using namespace irr;

static int failures = 0;
#define CHECK(cond)                                                     \
  do {                                                                  \
    if (!(cond)) {                                                      \
      std::printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);       \
      failures++;                                                       \
    }                                                                   \
  } while (0)

// A simple farm: the pump delivers flow_m3h when running into open valves,
// the meter pulses every 10 L, the module answers every tick.
struct Sim {
  Controller c;
  Inputs in;
  Outputs out;
  float flow_m3h = 18.0f;
  float p2_bar = 2.3f;
  bool pump_follows = true;   // DI4 mirrors the pump relay
  bool module_alive = true;
  float pulse_acc = 0;

  Sim() {
    in.grid_ok = true;
    in.auto_sel = true;
    in.now_ms = 1000;
    in.total_l = 0;
    set_p2(p2_bar);
    in.p1_ua = 4000 + 2.6f * 1600;
    in.last_ai_ms = in.now_ms;
  }
  void set_p2(float bar) { p2_bar = bar; in.p2_ua = 4000 + bar * 1600; }
  bool any_valve() const { for (bool v : out.zone) if (v) return true; return false; }

  void tick(uint32_t ms = 100) {
    in.now_ms += ms;
    if (module_alive) in.last_ai_ms = in.now_ms;
    if (pump_follows) in.pump_running = out.pump;
    bool flowing = out.pump && in.pump_running && any_valve();
    in.flow_m3h = flowing ? flow_m3h : 0;
    if (flowing) {
      float litres = flow_m3h * 1000.0f / 3600.0f * ms / 1000.0f;
      in.total_l += litres;
      pulse_acc += litres;
      if (pulse_acc >= 10) { pulse_acc -= 10; in.last_pulse_ms = in.now_ms; }
    }
    out = c.step(in);
  }
  void run_for(uint32_t ms) { for (uint32_t t = 0; t < ms; t += 100) tick(); }
};

static std::array<float, NZ> litres(float z1, float z2 = 0, float z3 = 0) {
  std::array<float, NZ> a{};
  a[0] = z1; a[1] = z2; a[2] = z3;
  return a;
}

static void test_valve_before_pump_and_finish() {
  Sim s;
  CHECK(s.c.run(litres(200), s.in));
  s.tick();
  CHECK(s.out.zone[0]);
  CHECK(!s.out.pump);
  s.run_for(2500);
  CHECK(!s.out.pump);                 // still inside the 3 s pre-start wait
  s.run_for(1000);
  CHECK(s.out.pump);
  for (int i = 0; i < 600 && s.out.pump; i++) s.tick();  // 200 L at 18 m3/h takes 40 s
  CHECK(!s.out.pump);
  CHECK(s.out.zone[0]);               // valve stays open while the pump runs down
  s.run_for(4000);
  CHECK(s.out.zone[0]);
  s.run_for(2000);
  CHECK(!s.out.zone[0]);
  CHECK(s.c.state() == State::IDLE);
  CHECK(s.c.fault().empty());
}

static void test_three_zones_open_one_second_apart() {
  Sim s;
  s.c.s.max_zones = 3;
  s.c.run(litres(500, 500, 500), s.in);
  s.tick();
  CHECK(s.out.zone[0] && !s.out.zone[1]);
  s.run_for(1000);
  CHECK(s.out.zone[1] && !s.out.zone[2]);
  s.run_for(1000);
  CHECK(s.out.zone[2]);
  CHECK(!s.out.pump);
}

static void test_max_zones_limits_group() {
  Sim s;
  s.c.s.max_zones = 1;
  s.c.run(litres(100, 1000), s.in);
  s.run_for(5000);
  CHECK(s.out.zone[0] && !s.out.zone[1]);
  s.run_for(30000);                   // zone 1 done (about 23 s), 5 s close, zone 2 opens
  CHECK(!s.out.zone[0] && s.out.zone[1]);
}

static void test_no_flow_trips() {
  Sim s;
  s.flow_m3h = 0;                     // pump runs but nothing moves
  s.c.run(litres(500), s.in);
  s.run_for(40000);
  CHECK(!s.out.pump);
  CHECK(s.c.fault() == "no flow after pump start");
  s.run_for(6000);
  CHECK(!s.out.zone[0]);
}

static void test_overpressure_trips() {
  Sim s;
  s.c.run(litres(5000), s.in);
  s.run_for(40000);
  CHECK(s.out.pump);
  s.set_p2(3.6f);
  s.run_for(6000);
  CHECK(!s.out.pump);
  CHECK(s.c.fault() == "overpressure on P2");
}

static void test_broken_sensor_trips() {
  Sim s;
  s.c.run(litres(5000), s.in);
  s.run_for(10000);
  s.in.p2_ua = 0;                     // cut wire reads 0 mA
  s.tick();
  CHECK(!s.out.pump);
  CHECK(s.c.fault().find("P2") != std::string::npos);
}

static void test_rs485_loss_trips_and_bench_mode_skips_it() {
  Sim s;
  s.module_alive = false;
  s.c.run(litres(5000), s.in);
  s.run_for(12000);
  CHECK(s.c.fault().find("RS485") != std::string::npos);

  Sim b;
  b.c.s.pressure_checks = false;
  b.module_alive = false;
  b.in.p1_ua = b.in.p2_ua = NAN;
  b.c.run(litres(5000), b.in);
  b.run_for(40000);
  CHECK(b.c.fault().empty());
  CHECK(b.out.pump);
}

static void test_burst_trips() {
  Sim s;
  s.c.s.zone_flow_m3h[0] = 18;
  s.c.run(litres(50000), s.in);
  s.run_for(40000);
  CHECK(s.c.state() == State::RUNNING);
  s.flow_m3h = 30;
  s.set_p2(0.3f);
  s.run_for(31000);
  CHECK(s.c.fault() == "burst: high flow with low pressure");
}

static void test_pump_feedback_mismatch_trips() {
  Sim s;
  s.pump_follows = false;             // kill switch off or contactor failed
  s.c.run(litres(5000), s.in);
  s.run_for(15000);
  CHECK(!s.out.pump);
  CHECK(!s.c.fault().empty());
}

static void test_selector_out_of_auto_trips() {
  Sim s;
  s.c.run(litres(5000), s.in);
  s.run_for(10000);
  s.in.auto_sel = false;
  s.tick();
  CHECK(!s.out.pump);
  CHECK(s.c.fault() == "selector left AUTO during a run");
}

static void test_grid_loss_and_guarded_resume() {
  Sim s;
  s.c.run(litres(1000), s.in);
  s.run_for(40000);
  float owed_before = s.c.owed()[0];
  CHECK(owed_before > 0);
  s.in.grid_ok = false;
  s.tick();
  CHECK(!s.out.pump);                 // pump off at once
  s.run_for(6000);
  CHECK(!s.out.zone[0]);
  CHECK(s.c.state() == State::WAIT_GRID);
  CHECK(s.c.owed()[0] > 0);           // water owed kept
  s.in.grid_ok = true;
  s.run_for(170000);
  CHECK(s.c.state() == State::WAIT_GRID);   // inside the 3 min stable wait
  s.run_for(15000);
  CHECK(s.out.zone[0]);
  CHECK(s.c.fault().empty());
}

static void test_auto_block_holds_resume() {
  Sim s;
  s.c.s.auto_resume = false;
  s.c.run(litres(1000), s.in);
  s.run_for(40000);
  s.in.grid_ok = false;
  s.run_for(6000);
  s.in.grid_ok = true;
  s.run_for(300000);
  CHECK(s.c.state() == State::WAIT_GRID);
  CHECK(!s.out.pump);
}

static void test_short_grid_blip_still_waits() {
  Sim s;
  s.c.run(litres(1000), s.in);
  s.run_for(40000);
  s.in.grid_ok = false;
  s.tick();
  s.in.grid_ok = true;                // back within the valve close delay
  s.run_for(10000);
  CHECK(s.c.state() == State::WAIT_GRID);
  CHECK(!s.out.pump);
}

static void test_dose_time_cap_and_weight() {
  Sim s;
  s.c.run(litres(50000), s.in);
  CHECK(!s.c.dose(2, 60, s.in));     // not running yet
  s.run_for(40000);
  CHECK(s.c.dose(2, 60, s.in));
  s.tick();
  CHECK(s.out.fert);
  s.run_for(61000);
  CHECK(!s.out.fert);                 // time cap

  s.in.tank_kg = 100;
  CHECK(s.c.dose(2, 600, s.in));
  s.tick();
  CHECK(s.out.fert);
  s.in.tank_kg = 97.9f;               // 2.1 kg gone
  s.tick();
  CHECK(!s.out.fert);
}

static void test_fault_blocks_runs_until_cleared() {
  Sim s;
  s.flow_m3h = 0;
  s.c.run(litres(500), s.in);
  s.run_for(46000);
  CHECK(!s.c.fault().empty());
  CHECK(!s.c.run(litres(500), s.in));
  s.c.clear_fault();
  s.flow_m3h = 18;
  CHECK(s.c.run(litres(500), s.in));
}

static void test_fallback_after_24h() {
  Sim s;
  std::array<float, NZ> fb{};
  fb.fill(100);
  uint32_t ha_seen = s.in.now_ms;
  s.c.maybe_fallback(s.in, ha_seen, 10, fb, true);
  CHECK(s.c.state() == State::IDLE);   // HA seen recently
  s.in.now_ms += 24u * 3600u * 1000u + 1000;
  s.c.maybe_fallback(s.in, ha_seen, 10, fb, true);
  CHECK(s.c.state() != State::IDLE);
  s.c.stop_all(s.in);
  s.run_for(6000);
  s.c.maybe_fallback(s.in, ha_seen, 10, fb, true);
  CHECK(s.c.state() == State::IDLE);   // once per day only
}

static void test_run_rejected_outside_auto() {
  Sim s;
  s.in.auto_sel = false;
  CHECK(!s.c.run(litres(100), s.in));
  CHECK(s.c.last_error() == "selector is not in AUTO");
}

static void test_fault_codes_and_screen_commands() {
  Sim s;
  s.flow_m3h = 0;
  s.c.run(litres(500), s.in);
  s.run_for(40000);
  CHECK(s.c.fault_code() == F_NO_FLOW_START);
  CHECK(std::string(fault_help(F_NO_FLOW_START)).size() > 0);
  s.c.clear_fault();
  CHECK(s.c.fault_code() == F_NONE);

  ScreenCmd c = decode_cmd(encode_cmd(9876, OP_RUN, 4, 3));
  CHECK(c.seq == 9876 && c.op == OP_RUN && c.zone == 4 && c.preset == 3);
  c = decode_cmd(encode_cmd(12345, OP_STOP_ALL, 0, 0));
  CHECK(c.seq == 2345 && c.op == OP_STOP_ALL);
  CHECK(decode_cmd(NAN).op == OP_NONE);
  CHECK(LITRE_PRESETS[2] == 2000);
}

int main() {
  test_fault_codes_and_screen_commands();
  test_valve_before_pump_and_finish();
  test_three_zones_open_one_second_apart();
  test_max_zones_limits_group();
  test_no_flow_trips();
  test_overpressure_trips();
  test_broken_sensor_trips();
  test_rs485_loss_trips_and_bench_mode_skips_it();
  test_burst_trips();
  test_pump_feedback_mismatch_trips();
  test_selector_out_of_auto_trips();
  test_grid_loss_and_guarded_resume();
  test_auto_block_holds_resume();
  test_short_grid_blip_still_waits();
  test_dose_time_cap_and_weight();
  test_fault_blocks_runs_until_cleared();
  test_fallback_after_24h();
  test_run_rejected_outside_auto();
  if (failures) { std::printf("%d failure(s)\n", failures); return 1; }
  std::printf("all irrigation logic tests passed\n");
  return 0;
}

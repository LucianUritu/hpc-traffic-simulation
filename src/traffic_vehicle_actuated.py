import os
import sys
import argparse
import csv

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
try:
    import traci
except ImportError:
    raise ImportError("TraCI not found. Set SUMO_HOME or install via pip.")

MIN_GREEN  = 10  
MAX_GREEN  = 60   
ALL_RED    = 3   
LOG_FILE   = "vehicle_actuated_log.csv"

# controller
class VehicleActuatedController:
    """
    Dla każdego sygnalizatora śledzi:
    - który kierunek ma teraz zielone
    - ile sekund już ma zielone
    - czy jest w fazie ALL_RED (przejściowej)
    """

    def __init__(self, min_green=MIN_GREEN, max_green=MAX_GREEN, all_red=ALL_RED):
        self.min_green = min_green
        self.max_green = max_green
        self.all_red   = all_red

        self._state    = {}
        self._log_rows = []

    def run(self, sumo_cfg, simulation_steps=3600, port=8813, gui=False):
        binary   = "sumo-gui" if gui else "sumo"
        sumo_cmd = [binary, "-c", sumo_cfg, "--no-warnings", "true"]

        print(f"[VA] Starting SUMO  cfg={sumo_cfg}")
        traci.start(sumo_cmd, port=port)

        try:
            self._init_tls_states()
            print(f"[VA] Controlling {len(self._state)} traffic lights")
            self._main_loop(simulation_steps)
        finally:
            traci.close()
            self._write_log()
            print(f"[VA] Done. Log saved to {LOG_FILE}")

    def _init_tls_states(self):
        """Zainicjuj stan dla każdego sygnalizatora w sieci."""
        for tls_id in traci.trafficlight.getIDList():
            links         = traci.trafficlight.getControlledLinks(tls_id)
            num_phases    = len(traci.trafficlight.getAllProgramLogics(tls_id)[0].getPhases())

            incoming = self._get_incoming_lanes(tls_id)

            self._state[tls_id] = {
                "current_phase":    0,          
                "green_timer":      0,          
                "in_all_red":       False,    
                "all_red_timer":    0,
                "num_phases":       num_phases,
                "incoming_lanes":   incoming, 
            }

    def _get_incoming_lanes(self, tls_id):
        """Zwraca słownik {phase_idx: [lane_ids]} — które pasy mają zielone w danej fazie."""
        phases       = traci.trafficlight.getAllProgramLogics(tls_id)[0].getPhases()
        links        = traci.trafficlight.getControlledLinks(tls_id)
        incoming     = {i: [] for i in range(len(phases))}

        for phase_idx, phase in enumerate(phases):
            state = phase.state
            for link_idx, char in enumerate(state):
                if char in ("G", "g") and link_idx < len(links):
                    for (from_lane, _, _) in links[link_idx]:
                        incoming[phase_idx].append(from_lane)
        return incoming

    def _main_loop(self, steps):
        for step in range(steps):
            traci.simulationStep()
            if traci.simulation.getMinExpectedNumber() == 0:
                break
            for tls_id in self._state:
                self._update_tls(tls_id, step)

    def _update_tls(self, tls_id, step):
        s = self._state[tls_id]

        if s["in_all_red"]:
            s["all_red_timer"] += 1
            if s["all_red_timer"] >= self.all_red:
                best_phase = self._pick_best_phase(tls_id)
                self._set_phase(tls_id, best_phase, step)
                s["current_phase"] = best_phase
                s["green_timer"]   = 0
                s["in_all_red"]    = False
                s["all_red_timer"] = 0
            return

        s["green_timer"] += 1

        if s["green_timer"] < self.min_green:
            return

        current_phase = s["current_phase"]
        best_phase    = self._pick_best_phase(tls_id)

        should_change = (best_phase != current_phase) or (s["green_timer"] >= self.max_green)

        if should_change:
            self._set_all_red(tls_id)
            s["in_all_red"]    = True
            s["all_red_timer"] = 0

    def _pick_best_phase(self, tls_id):
        """Wybierz fazę z największą kolejką czekających aut."""
        s           = self._state[tls_id]
        best_phase  = s["current_phase"]
        best_count  = -1

        for phase_idx, lanes in s["incoming_lanes"].items():
            if not lanes:
                continue
            waiting = sum(
                1 for lane in lanes
                for veh in traci.lane.getLastStepVehicleIDs(lane)
                if traci.vehicle.getSpeed(veh) < 0.1
            )
            if waiting > best_count:
                best_count = waiting
                best_phase = phase_idx

        return best_phase

    def _set_phase(self, tls_id, phase_idx, step):
        """Ustaw konkretną fazę i zaloguj zmianę."""
        traci.trafficlight.setPhase(tls_id, phase_idx)
        self._log_rows.append({
            "sim_step":     step,
            "sim_time":     traci.simulation.getTime(),
            "tls_id":       tls_id,
            "new_phase":    phase_idx,
            "reason":       "vehicle_actuated",
        })

    def _set_all_red(self, tls_id):
        """Wymuś fazę ALL_RED (wszystkie czerwone) dla bezpieczeństwa."""
        logic  = traci.trafficlight.getAllProgramLogics(tls_id)[0]
        phases = logic.getPhases()
        for idx, phase in enumerate(phases):
            if all(c in ("r", "R") for c in phase.state):
                traci.trafficlight.setPhase(tls_id, idx)
                return

    def _write_log(self):
        if not self._log_rows:
            print("[VA] No phase changes were made.")
            return
        with open(LOG_FILE, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=self._log_rows[0].keys())
            writer.writeheader()
            writer.writerows(self._log_rows)
        print(f"[VA] {len(self._log_rows)} phase changes logged → {LOG_FILE}")

# command line interface
def parse_args():
    p = argparse.ArgumentParser(description="Vehicle-Actuated Traffic Light Controller")
    p.add_argument("--cfg",      help="Ścieżka do .sumocfg")
    p.add_argument("--steps",    type=int, default=3600)
    p.add_argument("--port",     type=int, default=8813)
    p.add_argument("--min-green", type=int, default=MIN_GREEN)
    p.add_argument("--max-green", type=int, default=MAX_GREEN)
    p.add_argument("--gui",      action="store_true")
    return p.parse_args()


if __name__ == "__main__":
    args = parse_args()
    if not args.cfg:
        print("ERROR: podaj --cfg lub użyj --dry-run")
        sys.exit(1)
    ctrl = VehicleActuatedController(
        min_green=args.min_green,
        max_green=args.max_green,
    )
    ctrl.run(args.cfg, simulation_steps=args.steps, port=args.port, gui=args.gui)
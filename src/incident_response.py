import os
import sys
import argparse
import csv
import time
from pathlib import Path

if "SUMO_HOME" in os.environ:
    sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
try:
    import traci
    import traci.constants as tc
except ImportError:
    raise ImportError(
        "TraCI not found. Set SUMO_HOME or install 'traci' via pip."
    )

from bottleneckDetection import parse_osm_file, get_congestion

DEFAULT_CONGESTION_THRESHOLD = 0.70   # edges above this score are "congested"
DEFAULT_GREEN_EXTENSION      = 15     # extra seconds added to green phase (s)
DEFAULT_MIN_GREEN            = 10     # minimum green phase duration (s)
DEFAULT_MAX_GREEN            = 90     # cap so one direction never monopolises
DEFAULT_CHECK_INTERVAL       = 180     # re-evaluate congestion every N sim-steps
LOG_FILE                     = "incident_response_log.csv"

def build_edge_to_tls_map():
    """
    Returns a dict  {edge_id: [(tls_id, link_index), ...]}
    by walking every controlled link in the network at runtime.
    """
    edge_to_tls = {}
    for tls_id in traci.trafficlight.getIDList():
        links = traci.trafficlight.getControlledLinks(tls_id)
        for link_index, link_group in enumerate(links):
            for (from_edge_lane, _, _) in link_group:
                edge_id = from_edge_lane.rsplit("_", 1)[0]   # strip lane number
                edge_to_tls.setdefault(edge_id, []).append((tls_id, link_index))
    return edge_to_tls

def get_phase_info(tls_id):
    """Return (current_phase_index, list_of_traci.trafficlight.Phase objects)."""
    logic   = traci.trafficlight.getAllProgramLogics(tls_id)[0]
    phases  = logic.getPhases()
    cur_idx = traci.trafficlight.getPhase(tls_id)
    return cur_idx, list(phases)

class IncidentResponseController:
    def __init__(
        self,
        edgedata_file,
        congestion_threshold=DEFAULT_CONGESTION_THRESHOLD,
        green_extension=DEFAULT_GREEN_EXTENSION,
        min_green=DEFAULT_MIN_GREEN,
        max_green=DEFAULT_MAX_GREEN,
        check_interval=DEFAULT_CHECK_INTERVAL,
    ):
        self.edgedata_file       = edgedata_file
        self.threshold           = congestion_threshold
        self.green_extension     = green_extension
        self.min_green           = min_green
        self.max_green           = max_green
        self.check_interval      = check_interval

        self._edge_to_tls        = {}   
        self._log_rows           = []  
        self._congested_edges    = set()

    def run(self, sumo_cfg, simulation_steps=3600, port=8813, gui=False):
        """Start SUMO, run the adaptive loop, then close."""
        binary = "sumo-gui" if gui else "sumo"
        sumo_cmd = [binary, "-c", sumo_cfg, "--no-warnings", "true"]

        print(f"[IRM] Starting SUMO on port {port}  cfg={sumo_cfg}")
        traci.start(sumo_cmd, port=port)

        try:
            self._edge_to_tls = build_edge_to_tls_map()
            print(f"[IRM] Mapped {len(self._edge_to_tls)} edges → traffic lights")
            self._main_loop(simulation_steps)
        finally:
            traci.close()
            self._write_log()
            print(f"[IRM] Done. Log saved to {LOG_FILE}")

    def _main_loop(self, steps):
        step = 0
        while step < steps and traci.simulation.getMinExpectedNumber() > 0:
            traci.simulationStep()

            if step % self.check_interval == 0:
                self._update_congestion()
                self._apply_tl_adjustments(step)

            step += 1

    def _update_congestion(self):
        """
        Re-read edgedata XML (written by SUMO with --edgedata-output) and
        refresh the set of congested edges.

        Falls back to live TraCI occupancy when the file is not available yet
        (e.g. first interval hasn't closed).
        """
        df = None
        if os.path.exists(self.edgedata_file):
            df = parse_osm_file(self.edgedata_file)
            if df is not None and not df.empty:
                df = get_congestion(df)

        if df is not None and not df.empty:
            congested = df[df["congestion_score"] >= self.threshold]["edge_id"]
            self._congested_edges = set(congested.tolist())
        else:
            self._congested_edges = {
                e for e in traci.edge.getIDList()
                if traci.edge.getLastStepOccupancy(e) >= self.threshold * 100
            }

        print(
            f"[IRM] step={traci.simulation.getTime():.0f}s  "
            f"congested edges: {len(self._congested_edges)}"
        )

    def _apply_tl_adjustments(self, sim_step):
        """
        For every TLS that has at least one link fed by a congested edge:
          • extend green duration on congested-approach phases
          • reduce (or force minimum) green on non-congested-approach phases
        """
        affected_tls = {}  

        for edge_id in self._congested_edges:
            for (tls_id, link_idx) in self._edge_to_tls.get(edge_id, []):
                affected_tls.setdefault(tls_id, set()).add(link_idx)

        for tls_id, congested_links in affected_tls.items():
            self._adjust_single_tls(tls_id, congested_links, sim_step)

    def _adjust_single_tls(self, tls_id, congested_links, sim_step):
        """Rewrite phase durations for one traffic light."""
        try:
            cur_idx, phases = get_phase_info(tls_id)
        except Exception as exc:
            print(f"[IRM] WARNING: could not read phases for {tls_id}: {exc}")
            return

        logic      = traci.trafficlight.getAllProgramLogics(tls_id)[0]
        changed    = False
        new_phases = []

        for idx, phase in enumerate(phases):
            state    = phase.state        
            duration = phase.duration

            green_links = {i for i, c in enumerate(state) if c in ("G", "g")}
            is_congested_green = bool(green_links & congested_links)
            is_only_non_congest = green_links and not (green_links & congested_links)

            if is_congested_green:
                new_dur = min(duration + self.green_extension, self.max_green)
                if new_dur != duration:
                    changed = True
                    self._log("extend_green", tls_id, idx, duration, new_dur, sim_step)
                duration = new_dur

            elif is_only_non_congest:
                new_dur = duration

            new_phases.append(
                traci.trafficlight.Phase(
                    duration=duration,
                    state=state,
                    minDur=max(self.min_green, phase.minDur),
                    maxDur=min(self.max_green, phase.maxDur) if phase.maxDur > 0 else self.max_green,
                )
            )

        if changed:
            new_logic = traci.trafficlight.Logic(
                programID=logic.programID + "_irm",
                type=logic.type,
                currentPhaseIndex=cur_idx,
                phases=new_phases,
            )
            traci.trafficlight.setProgramLogic(tls_id, new_logic)
            traci.trafficlight.setProgram(tls_id, new_logic.programID)

    def _log(self, action, tls_id, phase_idx, old_dur, new_dur, sim_step):
        self._log_rows.append({
            "sim_step": sim_step,
            "sim_time": traci.simulation.getTime(),
            "action":   action,
            "tls_id":   tls_id,
            "phase_idx": phase_idx,
            "old_duration": old_dur,
            "new_duration": new_dur,
            "delta": new_dur - old_dur,
        })

    def _write_log(self):
        if not self._log_rows:
            print("[IRM] No phase adjustments were made.")
            return
        with open(LOG_FILE, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=self._log_rows[0].keys())
            writer.writeheader()
            writer.writerows(self._log_rows)
        print(f"[IRM] {len(self._log_rows)} adjustments logged → {LOG_FILE}")

def parse_args():
    p = argparse.ArgumentParser(description="Incident Response Module — adaptive TL control")
    p.add_argument("--cfg",        help="Path to .sumocfg file")
    p.add_argument("--edgedata",   help="Path to edgedata XML (live or pre-computed)")
    p.add_argument("--steps",      type=int, default=3600, help="Simulation steps to run (default 3600)")
    p.add_argument("--port",       type=int, default=8813, help="TraCI port (default 8813)")
    p.add_argument("--threshold",  type=float, default=DEFAULT_CONGESTION_THRESHOLD,
                   help=f"Congestion score threshold 0-1 (default {DEFAULT_CONGESTION_THRESHOLD})")
    p.add_argument("--extension",  type=int, default=DEFAULT_GREEN_EXTENSION,
                   help=f"Seconds to extend green phase (default {DEFAULT_GREEN_EXTENSION})")
    p.add_argument("--interval",   type=int, default=DEFAULT_CHECK_INTERVAL,
                   help=f"Steps between congestion checks (default {DEFAULT_CHECK_INTERVAL})")
    p.add_argument("--gui",        action="store_true", help="Launch sumo-gui instead of sumo")
    return p.parse_args()


if __name__ == "__main__":
    args = parse_args()
    if not args.cfg or not args.edgedata:
        print("ERROR: --cfg and --edgedata are required when not using --dry-run")
        print("       For testing without SUMO, use: python incident_response.py --dry-run")
        sys.exit(1)
    ctrl = IncidentResponseController(
        edgedata_file        = args.edgedata,
        congestion_threshold = args.threshold,
        green_extension      = args.extension,
        check_interval       = args.interval,
    )
    ctrl.run(
        sumo_cfg         = args.cfg,
        simulation_steps = args.steps,
        port             = args.port,
        gui              = args.gui,
    )
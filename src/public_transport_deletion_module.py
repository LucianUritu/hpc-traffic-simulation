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

PUBLIC_TRANSPORT_CLASSES = {"bus", "coach", "tram", "rail", "subway", "trolleybus"}

PUBLIC_TRANSPORT_PREFIXES = ("bus_", "tram_", "pt_", "public_")

LOG_FILE = "public_transport_log.csv"


# main identification function
def is_public_transport(vehicle_id):
    """
    Zwraca True jeśli pojazd to transport publiczny.
    Sprawdza dwa kryteria:
    1. vClass pojazdu (typ zdefiniowany w .rou.xml)
    2. Prefix ID pojazdu (np. "bus_42")
    """
    try:
        vclass = traci.vehicle.getVehicleClass(vehicle_id)
        if vclass in PUBLIC_TRANSPORT_CLASSES:
            return True, f"vClass={vclass}"
    except Exception:
        pass

    for prefix in PUBLIC_TRANSPORT_PREFIXES:
        if vehicle_id.startswith(prefix):
            return True, f"prefix={prefix}"

    return False, None


# controller
class PublicTransportModule:

    def __init__(self, remove=True):
        """
        remove: jeśli True — usuwa pojazdy PT z symulacji
                jeśli False — tylko je identyfikuje i loguje (tryb obserwacji)
        """
        self.remove    = remove
        self._log_rows = []
        self._removed  = set() 

    def run(self, sumo_cfg, simulation_steps=3600, port=8813, gui=False):
        binary   = "sumo-gui" if gui else "sumo"
        sumo_cmd = [binary, "-c", sumo_cfg, "--no-warnings", "true"]

        print(f"[PT] Starting SUMO  cfg={sumo_cfg}")
        print(f"[PT] Mode: {'REMOVE' if self.remove else 'OBSERVE ONLY'}")
        traci.start(sumo_cmd, port=port)

        try:
            self._main_loop(simulation_steps)
        finally:
            traci.close()
            self._write_log()
            print(f"[PT] Done. Found {len(self._log_rows)} public transport vehicles.")

    def _main_loop(self, steps):
        for step in range(steps):
            traci.simulationStep()
            if traci.simulation.getMinExpectedNumber() == 0:
                break
            self._process_step(step)

    def _process_step(self, step):
        for veh_id in traci.vehicle.getIDList():
            if veh_id in self._removed:
                continue

            is_pt, reason = is_public_transport(veh_id)
            if not is_pt:
                continue

            try:
                edge_id  = traci.vehicle.getRoadID(veh_id)
                speed    = traci.vehicle.getSpeed(veh_id)
                vclass   = traci.vehicle.getVehicleClass(veh_id)
                sim_time = traci.simulation.getTime()
            except Exception:
                continue

            print(f"[PT] step={step}  Found PT vehicle: {veh_id}  ({reason})  edge={edge_id}")

            self._log_rows.append({
                "sim_step":   step,
                "sim_time":   sim_time,
                "vehicle_id": veh_id,
                "vclass":     vclass,
                "reason":     reason,
                "edge_id":    edge_id,
                "speed":      round(speed, 2),
                "action":     "removed" if self.remove else "observed",
            })

            if self.remove:
                traci.vehicle.remove(veh_id)
                self._removed.add(veh_id)

    def _write_log(self):
        if not self._log_rows:
            print("[PT] No public transport vehicles found.")
            return
        with open(LOG_FILE, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=self._log_rows[0].keys())
            writer.writeheader()
            writer.writerows(self._log_rows)
        print(f"[PT] {len(self._log_rows)} vehicles logged → {LOG_FILE}")

# command line interface
def parse_args():
    p = argparse.ArgumentParser(description="Public Transport Module")
    p.add_argument("--cfg",      help="Ścieżka do .sumocfg")
    p.add_argument("--steps",    type=int, default=3600)
    p.add_argument("--port",     type=int, default=8813)
    p.add_argument("--observe",  action="store_true",
                   help="Tylko obserwuj PT, nie usuwaj (domyślnie: usuwa)")
    p.add_argument("--gui",      action="store_true")
    return p.parse_args()


if __name__ == "__main__":
    args = parse_args()
    if not args.cfg:
        print("ERROR: podaj --cfg lub użyj --dry-run")
        sys.exit(1)
    ctrl = PublicTransportModule(remove=not args.observe)
    ctrl.run(args.cfg, simulation_steps=args.steps, port=args.port, gui=args.gui)
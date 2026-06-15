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

LOG_FILE       = "mode_shift_log.csv"
BUS_TYPE       = "bus"
BUS_LENGTH     = 12.0
BUS_MAX_SPEED  = 13.9 
CARS_PER_BUS   = 4


class ModeShiftModule:

    def __init__(self, cars_per_bus=CARS_PER_BUS):
        self.cars_per_bus    = cars_per_bus
        self._log_rows       = []
        self._bus_counter    = 0
        self._waiting_buffer = {} 

    def run(self, sumo_cfg, simulation_steps=3600, port=8813, gui=False):
        binary   = "sumo-gui" if gui else "sumo"
        sumo_cmd = [binary, "-c", sumo_cfg, "--no-warnings", "true"]

        print(f"[MS] Starting SUMO  cfg={sumo_cfg}")
        print(f"[MS] Ratio: {self.cars_per_bus} cars → 1 bus")
        traci.start(sumo_cmd, port=port)

        try:
            self._ensure_bus_type()
            self._main_loop(simulation_steps)
        finally:
            traci.close()
            self._write_log()
            print(f"[MS] Done. Made {len(self._log_rows)} substitutions.")

    def _ensure_bus_type(self):
        if BUS_TYPE not in traci.vehicletype.getIDList():
            traci.vehicletype.copy("DEFAULT_VEHTYPE", BUS_TYPE)
            traci.vehicletype.setLength(BUS_TYPE, BUS_LENGTH)
            traci.vehicletype.setMaxSpeed(BUS_TYPE, BUS_MAX_SPEED)
            traci.vehicletype.setVehicleClass(BUS_TYPE, "bus")
            print("[MS] Created bus type dynamically")

    def _main_loop(self, steps):
        for step in range(steps):
            traci.simulationStep()
            if traci.simulation.getMinExpectedNumber() == 0:
                break
            self._process_step(step)

    def _process_step(self, step):
        for veh_id in traci.vehicle.getIDList():
            if veh_id.startswith("ms_bus_"):
                continue
            try:
                edge_id = traci.vehicle.getRoadID(veh_id)
                speed   = traci.vehicle.getSpeed(veh_id)
            except Exception:
                continue

            if speed < 0.5:
                self._waiting_buffer.setdefault(edge_id, [])
                if veh_id not in self._waiting_buffer[edge_id]:
                    self._waiting_buffer[edge_id].append(veh_id)

            if len(self._waiting_buffer.get(edge_id, [])) >= self.cars_per_bus:
                self._substitute(edge_id, step)

    def _substitute(self, edge_id, step):
        cars_to_remove = self._waiting_buffer[edge_id][:self.cars_per_bus]
        self._waiting_buffer[edge_id] = self._waiting_buffer[edge_id][self.cars_per_bus:]

        lead_car = cars_to_remove[0]
        try:
            route_edges = traci.vehicle.getRoute(lead_car)
            pos         = traci.vehicle.getPosition(lead_car)
            lane_idx    = traci.vehicle.getLaneIndex(lead_car)
        except Exception:
            return

        for car_id in cars_to_remove:
            if car_id in traci.vehicle.getIDList():
                traci.vehicle.remove(car_id)

        self._bus_counter += 1
        bus_id    = f"ms_bus_{self._bus_counter}"
        bus_route = f"ms_route_{self._bus_counter}"

        if bus_route not in traci.route.getIDList():
            traci.route.add(bus_route, list(route_edges))

        traci.vehicle.add(bus_id, bus_route, typeID=BUS_TYPE)
        traci.vehicle.moveToXY(bus_id, edge_id, lane_idx, pos[0], pos[1], keepRoute=1)

        sim_time = traci.simulation.getTime()
        print(f"[MS] step={step}  Replaced {len(cars_to_remove)} cars → {bus_id}  edge={edge_id}")

        self._log_rows.append({
            "sim_step":     step,
            "sim_time":     sim_time,
            "bus_id":       bus_id,
            "edge_id":      edge_id,
            "cars_removed": len(cars_to_remove),
            "car_ids":      ",".join(cars_to_remove),
        })

    def _write_log(self):
        if not self._log_rows:
            print("[MS] No substitutions made.")
            return
        with open(LOG_FILE, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=self._log_rows[0].keys())
            writer.writeheader()
            writer.writerows(self._log_rows)
        print(f"[MS] {len(self._log_rows)} substitutions logged → {LOG_FILE}")

def parse_args():
    p = argparse.ArgumentParser(description="Mode Shift Module")
    p.add_argument("--cfg",     help="Sciezka do .sumocfg")
    p.add_argument("--steps",   type=int, default=3600)
    p.add_argument("--port",    type=int, default=8813)
    p.add_argument("--ratio",   type=int, default=CARS_PER_BUS,
                   help=f"Ile aut zastepuje 1 bus (domyslnie {CARS_PER_BUS})")
    p.add_argument("--gui",     action="store_true")
    return p.parse_args()


if __name__ == "__main__":
    args = parse_args()
    if not args.cfg:
        print("ERROR: podaj --cfg lub uzyj --dry-run")
        sys.exit(1)
    ctrl = ModeShiftModule(cars_per_bus=args.ratio)
    ctrl.run(args.cfg, simulation_steps=args.steps, port=args.port, gui=args.gui)
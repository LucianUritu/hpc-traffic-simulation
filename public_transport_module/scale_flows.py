"""
written by ivars. used to scale demand files made up of flow elements

scale_flows.py — Scale PT frequency in a SUMO ptlines2flows.py output file.

The ptlines2flows.py tool (with --osm-routes) produces a <routes> file containing:
  - <route id="TYPE_LINEREF" ...> standalone route definitions with nested <stop> elements
  - <flow id="TYPE_LINEREF" type="..." route="TYPE_LINEREF" begin="..." end="..." OR number="..." period="SECS" line="LINEREF">
    with optional <param> children

  The 'line' attribute on <flow> uses the format "lineRefOrig:identifier" (e.g. "32:0", "32:1"
  for opposite directions, "N65:0" for line N65)(identifier could also be a string). The flow 'id' is "type_lineRef"
  (e.g. "bus_32:0", "tram_N65:0").

Scaling logic:
  - For <flow>:  new_period = original_period / scale_factor
    A scale > 1 increases frequency (shorter headway); scale < 1 reduces it.

    The 'number' attribute (looped/joined lines) is also rescaled: new_number = round(orig * scale)

  <route> elements are never modified.

Usage:
    python scale_flows.py -i flows.rou.xml -o flows_scaled.rou.xml -s 1.5
    python scale_flows.py -i flows.rou.xml -o flows_scaled.rou.xml -s 2.0 --min-period 60
"""

import argparse
import xml.etree.ElementTree as ET


def line_base(line_attr):
    #Return the base line number from a 'lineRefOrig:count' string (e.g. '32:0' -> '32').
    return line_attr.split(":")[0] if line_attr else line_attr


def scale_flows(input_file, output_file, scale, min_period, max_period):
    tree = ET.parse(input_file)
    root = tree.getroot()

    flows  = [e for e in root if e.tag == "flow"]
    routes = [e for e in root if e.tag == "route"]

    if not flows:
        print("No <flow> elements found in the file.")
        return

    print(f"Found {len(routes)} route(s) and {len(flows)} flow(s).")
    print(f"Scale factor: {scale}x  ({'higher' if scale > 1 else 'lower'} frequency)")

    modified = 0
    skipped  = 0

    for flow in flows:
        flow_id = flow.get("id", "?")
        line = flow.get("line", flow_id)

        period_str = flow.get("period")
        number_str = flow.get("number")

        if period_str is None and number_str is None:
            print(f"  [SKIP] Flow '{flow_id}': no 'period' or 'number' attribute found.")
            skipped += 1
            continue

        if period_str is not None:
            orig_period = float(period_str)
            new_period  = orig_period / scale

            clamped = False
            if min_period and new_period < min_period:
                new_period = min_period
                clamped = True
            if max_period and new_period > max_period:
                new_period = max_period
                clamped = True

            orig_freq = 3600 / orig_period
            new_freq  = 3600 / new_period
            clamp_str = f"  [CLAMPED to {new_period:.1f}s]" if clamped else ""

            print(f" '{flow_id}' (line={line}): "
                  f"old period: {orig_period:.0f}s ({orig_freq:.2f}/h) → "
                  f"new period: {new_period:.1f}s ({new_freq:.2f}/h){clamp_str}")

            flow.set("period", f"{int(round(new_period))}")

        if number_str is not None:
            orig_number = int(number_str)
            new_number  = max(1, round(orig_number * scale))
            print(f" '{flow_id}' (line={line}): number {orig_number} → {new_number}")
            
            flow.set("number", str(new_number))

        modified += 1

    print(f"Summary: {modified} flow(s) modified, {skipped} skipped.")


    ET.indent(root, space="    ")
    tree.write(output_file, encoding="unicode", xml_declaration=True)
    print(f"Output written to '{output_file}'.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("-i", "--input",  required=True, help="Input flows .rou.xml (output of ptlines2flows.py)")
    parser.add_argument("-o", "--output", required=True, help="Output scaled .rou.xml file")
    parser.add_argument("-s", "--scale",  type=float, required=True, help="Scale factor (e.g. 1.5 = 50%% more freq, 2.0 = double, 0.5 = half). New period = original_period / scale.")
    parser.add_argument("--min-period", type=float, default=None, help="Minimum allowed period in seconds (e.g. 60). Prevents unrealistically short headways after scaling.")
    parser.add_argument("--max-period", type=float, default=None, help="Maximum allowed period in seconds after scaling.")
    args = parser.parse_args()

    if args.scale <= 0:
        print("Error: scale factor must be > 0.")
        return

    scale_flows(
        input_file=args.input,
        output_file=args.output,
        scale=args.scale,
        min_period=args.min_period,
        max_period=args.max_period,
    )


if __name__ == "__main__":
    main()

# polymorphic petri net renderers supporting both pm4py graphviz and a sugiyama-style matplotlib renderer
# uses cycle-breaking, longest-path layering, virtual edge waypoints, and barycenter crossing minimization
# so arrows route smoothly around nodes without overlapping

from abc import ABC, abstractmethod
from collections import defaultdict
import math
import os
import shutil
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as patches
from matplotlib.path import Path
import matplotlib.pyplot as plt


class BasePetriNetRenderer(ABC):
    """abstract base class for rendering a discovered petri net to png or svg."""

    # constructor
    def __init__(self, rankdir="LR"):
        normalized_dir = str(rankdir).strip().upper()
        if normalized_dir not in ("LR", "TB"):
            normalized_dir = "LR"
        # attributes
        self._rankdir = normalized_dir

    # getters
    def get_rankdir(self):
        return self._rankdir

    @abstractmethod
    def get_renderer_name(self):
        """return a readable name for this renderer backend."""

    @abstractmethod
    def is_available(self):
        """return True if this renderer's external dependencies are available."""

    # methods
    @abstractmethod
    def render_to_file(self, discovery_result, output_path, dpi=None):
        """render the petri net and markings to output_path (.png or .svg)."""


class GraphvizPetriNetRenderer(BasePetriNetRenderer):
    """uses pm4py's graphviz renderer with clean spacing attributes when 'dot' is installed."""

    # getters
    def get_renderer_name(self):
        return f"PM4Py Graphviz ({self._rankdir})"

    def is_available(self):
        return shutil.which("dot") is not None

    # methods
    def render_to_file(self, discovery_result, output_path, dpi=None):
        if not self.is_available():
            raise RuntimeError(
                "Graphviz 'dot' executable is not installed on PATH."
            )

        from pm4py.visualization.petri_net import visualizer as pn_visualizer

        petri_net = discovery_result.get_petri_net()
        initial_marking = discovery_result.get_initial_marking()
        final_marking = discovery_result.get_final_marking()

        output_format = os.path.splitext(output_path)[1].lstrip(".").lower() or "png"
        parameters = {
            pn_visualizer.Variants.WO_DECORATION.value.Parameters.FORMAT: output_format,
            "bgcolor": "white",
            "rankdir": self._rankdir,
        }
        gviz = pn_visualizer.apply(
            petri_net,
            initial_marking,
            final_marking,
            parameters=parameters,
        )

        # apply readable graph spacing and smooth spline routing
        gviz.attr(
            rankdir=self._rankdir,
            splines="spline",
            nodesep="0.65",
            ranksep="0.95",
            pad="0.45",
            overlap="false",
            fontname="Helvetica",
        )
        gviz.attr("node", fontname="Helvetica", fontsize="10")
        gviz.attr("edge", color="#334155", arrowsize="0.8")

        parent_dir = os.path.dirname(os.path.abspath(output_path))
        if parent_dir and not os.path.exists(parent_dir):
            os.makedirs(parent_dir, exist_ok=True)

        pn_visualizer.save(gviz, output_path)
        return output_path


class MatplotlibPetriNetRenderer(BasePetriNetRenderer):
    """built-in sugiyama layered petri net renderer using matplotlib.

    breaks cycles for layering, inserts virtual waypoints for long-span edges,
    runs barycenter sweeps to reduce crossings, and routes loop back-edges
    through dedicated outer lanes so arrows never cut through node labels.
    """

    # constructor
    def __init__(self, rankdir="LR"):
        super().__init__(rankdir=rankdir)

    # getters
    def get_renderer_name(self):
        return f"Built-in Layered ({self._rankdir})"

    def is_available(self):
        return True

    # methods
    def render_to_file(self, discovery_result, output_path, dpi=None):
        petri_net = discovery_result.get_petri_net()
        initial_marking = discovery_result.get_initial_marking()
        final_marking = discovery_result.get_final_marking()

        places = list(petri_net.places)
        transitions = list(petri_net.transitions)
        arcs = list(petri_net.arcs)

        # assign clean, short display names for verbose alpha-miner place tuples
        place_labels = self._build_clean_place_labels(
            places,
            initial_marking,
            final_marking,
        )

        # compute node sizes before layout so spacing adapts cleanly
        node_sizes = self._compute_node_sizes(places, transitions)

        # run sugiyama layered layout with virtual waypoints
        layout_data = self._compute_sugiyama_layout(
            places=places,
            transitions=transitions,
            arcs=arcs,
            initial_marking=initial_marking,
            final_marking=final_marking,
        )

        positions = layout_data["positions"]
        forward_routes = layout_data["forward_routes"]
        back_arcs = layout_data["back_arcs"]
        same_layer_arcs = layout_data["same_layer_arcs"]

        # transform coordinates if Top-to-Bottom direction is selected
        if self._rankdir == "TB":
            positions = {
                node: (y_val, -x_val)
                for node, (x_val, y_val) in positions.items()
            }

        # compute bounds including outer loop lanes
        if positions:
            all_x = [coord[0] for coord in positions.values()]
            all_y = [coord[1] for coord in positions.values()]
            x_min, x_max = min(all_x), max(all_x)
            y_min, y_max = min(all_y), max(all_y)
        else:
            x_min, x_max, y_min, y_max = -2.0, 2.0, -2.0, 2.0

        loop_padding = 1.2 + 0.45 * min(len(back_arcs), 10)
        if self._rankdir == "LR":
            y_min -= loop_padding
            y_max += loop_padding
            x_min -= 2.0
            x_max += 2.0
        else:
            x_min -= loop_padding + 1.2
            x_max += loop_padding + 1.2
            y_min -= 1.8
            y_max += 1.8

        x_span = max(x_max - x_min, 4.0)
        y_span = max(y_max - y_min, 3.0)

        # match figure aspect ratio to graph bounds so there is no wasted whitespace
        # and scale font sizes from inches-per-data-unit so text always fits inside boxes
        inches_per_unit = 0.72
        if x_span * inches_per_unit > 44.0:
            inches_per_unit = 44.0 / x_span
        if y_span * inches_per_unit > 32.0:
            inches_per_unit = min(inches_per_unit, 32.0 / y_span)
        inches_per_unit = max(0.32, inches_per_unit)

        fig_width = max(10.0, x_span * inches_per_unit + 1.4)
        fig_height = max(5.5, y_span * inches_per_unit + 1.8)
        transition_fontsize = max(6.0, min(9.5, inches_per_unit * 12.2))
        place_fontsize = max(5.8, min(8.2, inches_per_unit * 10.5))

        render_dpi = int(dpi) if dpi is not None else 150
        figure, axis = plt.subplots(figsize=(fig_width, fig_height), dpi=render_dpi)
        figure.patch.set_facecolor("white")
        axis.set_facecolor("white")

        # 1. draw forward routed arcs (through virtual corridors)
        self._draw_forward_routes(
            axis=axis,
            forward_routes=forward_routes,
            positions=positions,
            node_sizes=node_sizes,
        )

        # 2. draw same-layer arcs with subtle side bends
        self._draw_same_layer_arcs(
            axis=axis,
            same_layer_arcs=same_layer_arcs,
            positions=positions,
            node_sizes=node_sizes,
        )

        # 3. draw back-edges (loops) along staggered outer channels
        self._draw_back_arcs(
            axis=axis,
            back_arcs=back_arcs,
            positions=positions,
            node_sizes=node_sizes,
            envelope=(x_min, x_max, y_min, y_max),
        )

        # 4. draw places & transitions on top so labels are never obscured by lines
        self._draw_places(
            axis=axis,
            places=places,
            positions=positions,
            place_labels=place_labels,
            initial_marking=initial_marking,
            final_marking=final_marking,
            label_fontsize=place_fontsize,
        )
        self._draw_transitions(
            axis=axis,
            transitions=transitions,
            positions=positions,
            node_sizes=node_sizes,
            label_fontsize=transition_fontsize,
        )

        # title and legend
        title_text = (
            f"{discovery_result.get_algorithm_name()} — {discovery_result.get_dataset_label()} "
            f"({len(places)} places, {len(transitions)} transitions, {len(arcs)} arcs)"
        )
        axis.set_title(title_text, fontsize=12, fontweight="bold", pad=12, color="#0F172A")
        self._add_legend(axis)

        axis.set_xlim(x_min, x_max)
        axis.set_ylim(y_min, y_max)
        axis.set_aspect("equal")
        axis.axis("off")

        parent_dir = os.path.dirname(os.path.abspath(output_path))
        if parent_dir and not os.path.exists(parent_dir):
            os.makedirs(parent_dir, exist_ok=True)

        figure.savefig(output_path, bbox_inches="tight", facecolor="white", dpi=render_dpi)
        plt.close(figure)
        return output_path

    @staticmethod
    def _build_clean_place_labels(places, initial_marking, final_marking):
        """shorten long alpha-miner set-tuple place names into concise p1, p2, ... labels."""
        labels = {}
        counter = 1
        sorted_places = sorted(places, key=lambda place: str(place.name))

        for place in sorted_places:
            raw_name = str(place.name)
            if initial_marking.get(place, 0) > 0 and len(raw_name) > 14:
                labels[place] = "start"
            elif final_marking.get(place, 0) > 0 and len(raw_name) > 14:
                labels[place] = "end"
            elif len(raw_name) <= 12 and "{" not in raw_name:
                labels[place] = raw_name
            else:
                labels[place] = f"p{counter}"
                counter += 1
        return labels

    @staticmethod
    def _compute_node_sizes(places, transitions):
        """return (width, height, shape) geometry for each petri net node."""
        sizes = {}
        for place in places:
            sizes[place] = (0.76, 0.76, "circle")

        for transition in transitions:
            if transition.label is None:
                sizes[transition] = (0.34, 0.88, "tau")
            else:
                wrapped = textwrap.fill(str(transition.label), width=15)
                lines = wrapped.splitlines()
                max_chars = max(len(line) for line in lines) if lines else 6
                box_width = max(1.75, min(2.65, 0.145 * max_chars + 0.55))
                box_height = max(0.84, 0.38 * len(lines) + 0.36)
                sizes[transition] = (box_width, box_height, "box")
        return sizes

    def _compute_sugiyama_layout(
        self,
        places,
        transitions,
        arcs,
        initial_marking,
        final_marking,
    ):
        """compute layered coordinates with virtual waypoints and crossing minimization."""
        all_nodes = places + transitions
        outgoing = defaultdict(list)
        incoming = defaultdict(list)

        for arc in arcs:
            outgoing[arc.source].append(arc.target)
            incoming[arc.target].append(arc.source)

        # deterministic neighbor ordering
        def node_sort_key(node):
            is_place = node in places
            label = getattr(node, "label", None) or getattr(node, "name", "")
            return (0 if is_place else 1, str(label))

        for node in all_nodes:
            outgoing[node].sort(key=node_sort_key)

        # step 1: classify back-edges via iterative DFS starting from initial marking
        start_nodes = [place for place in places if initial_marking.get(place, 0) > 0]
        start_nodes += [
            node for node in sorted(all_nodes, key=node_sort_key)
            if not incoming[node] and node not in start_nodes
        ]
        for node in sorted(all_nodes, key=node_sort_key):
            if node not in start_nodes:
                start_nodes.append(node)

        visit_state = {}  # 0=unvisited, 1=visiting(on stack), 2=done
        back_edge_set = set()

        for root in start_nodes:
            if visit_state.get(root, 0) != 0:
                continue
            stack = [(root, 0)]
            visit_state[root] = 1
            while stack:
                current, child_index = stack[-1]
                neighbors = outgoing[current]
                if child_index < len(neighbors):
                    stack[-1] = (current, child_index + 1)
                    neighbor = neighbors[child_index]
                    state = visit_state.get(neighbor, 0)
                    if state == 0:
                        visit_state[neighbor] = 1
                        stack.append((neighbor, 0))
                    elif state == 1:
                        back_edge_set.add((current, neighbor))
                else:
                    visit_state[current] = 2
                    stack.pop()

        # build forward DAG adjacency
        dag_out = defaultdict(list)
        dag_in = defaultdict(list)
        for arc in arcs:
            if (arc.source, arc.target) not in back_edge_set and arc.source != arc.target:
                dag_out[arc.source].append(arc.target)
                dag_in[arc.target].append(arc.source)

        # step 2: longest-path layer assignment on the forward DAG
        in_degree = {node: len(dag_in[node]) for node in all_nodes}
        topo_order = []
        ready = [node for node in all_nodes if in_degree[node] == 0]
        ready.sort(key=node_sort_key)

        while ready:
            node = ready.pop(0)
            topo_order.append(node)
            for neighbor in dag_out[node]:
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    ready.append(neighbor)

        # safety fallback if any node remained
        for node in all_nodes:
            if node not in topo_order:
                topo_order.append(node)

        layer_of = {node: 0 for node in all_nodes}
        for node in topo_order:
            for neighbor in dag_out[node]:
                if layer_of[neighbor] < layer_of[node] + 1:
                    layer_of[neighbor] = layer_of[node] + 1

        # pull zero-indegree non-initial nodes rightwards closer to their children
        initial_set = {place for place in places if initial_marking.get(place, 0) > 0}
        for node in reversed(topo_order):
            if node not in initial_set and not dag_in[node] and dag_out[node]:
                layer_of[node] = max(0, min(layer_of[child] for child in dag_out[node]) - 1)

        # keep final marking places on the far right layer
        final_places = [place for place in places if final_marking.get(place, 0) > 0]
        if final_places:
            max_layer = max(layer_of.values(), default=0)
            for final_place in final_places:
                if layer_of[final_place] < max_layer:
                    layer_of[final_place] = max_layer

        # step 3: insert virtual waypoint nodes for long forward edges (span > 1)
        layer_nodes = defaultdict(list)
        for node in all_nodes:
            layer_nodes[layer_of[node]].append(node)

        virtual_adj_out = defaultdict(list)
        virtual_adj_in = defaultdict(list)
        forward_routes = []
        back_arcs = []
        same_layer_arcs = []
        dummy_counter = 0

        for arc in arcs:
            src, dst = arc.source, arc.target
            if src == dst or layer_of[dst] < layer_of[src]:
                back_arcs.append(arc)
                continue
            if layer_of[dst] == layer_of[src]:
                same_layer_arcs.append(arc)
                continue

            span = layer_of[dst] - layer_of[src]
            if span == 1:
                virtual_adj_out[src].append(dst)
                virtual_adj_in[dst].append(src)
                forward_routes.append([src, dst])
            else:
                route = [src]
                prev_node = src
                for mid_layer in range(layer_of[src] + 1, layer_of[dst]):
                    dummy_id = ("__dummy__", dummy_counter)
                    dummy_counter += 1
                    layer_nodes[mid_layer].append(dummy_id)
                    virtual_adj_out[prev_node].append(dummy_id)
                    virtual_adj_in[dummy_id].append(prev_node)
                    route.append(dummy_id)
                    prev_node = dummy_id
                virtual_adj_out[prev_node].append(dst)
                virtual_adj_in[dst].append(prev_node)
                route.append(dst)
                forward_routes.append(route)

        # step 4: barycenter crossing minimization (12 forward/backward sweeps)
        sorted_layers = sorted(layer_nodes.keys())
        for layer_idx in sorted_layers:
            layer_nodes[layer_idx].sort(
                key=lambda item: (
                    1 if isinstance(item, tuple) else 0,
                    str(getattr(item, "label", None) or getattr(item, "name", item)),
                )
            )

        order_index = {}
        for layer_idx in sorted_layers:
            for pos_idx, item in enumerate(layer_nodes[layer_idx]):
                order_index[item] = float(pos_idx)

        for _sweep in range(12):
            # forward sweep (left -> right)
            for layer_idx in sorted_layers[1:]:
                def forward_barycenter(item):
                    preds = virtual_adj_in.get(item, [])
                    if not preds:
                        return order_index[item]
                    return sum(order_index[p] for p in preds) / len(preds)

                layer_nodes[layer_idx].sort(key=forward_barycenter)
                for pos_idx, item in enumerate(layer_nodes[layer_idx]):
                    order_index[item] = float(pos_idx)

            # backward sweep (right -> left)
            for layer_idx in reversed(sorted_layers[:-1]):
                def backward_barycenter(item):
                    succs = virtual_adj_out.get(item, [])
                    if not succs:
                        return order_index[item]
                    return sum(order_index[s] for s in succs) / len(succs)

                layer_nodes[layer_idx].sort(key=backward_barycenter)
                for pos_idx, item in enumerate(layer_nodes[layer_idx]):
                    order_index[item] = float(pos_idx)

        # step 5: assign clean (x, y) coordinates with generous non-overlapping spacing
        x_spacing = 3.55
        real_node_gap = 2.05
        dummy_gap = 0.85

        positions = {}
        y_coords = {}

        for layer_idx in sorted_layers:
            items = layer_nodes[layer_idx]
            # give real nodes generous vertical spacing and dummy waypoints sleek lanes
            offsets = [0.0]
            for idx in range(1, len(items)):
                prev_is_dummy = isinstance(items[idx - 1], tuple)
                curr_is_dummy = isinstance(items[idx], tuple)
                if prev_is_dummy and curr_is_dummy:
                    step_gap = dummy_gap
                elif prev_is_dummy or curr_is_dummy:
                    step_gap = 1.35
                else:
                    step_gap = real_node_gap
                offsets.append(offsets[-1] + step_gap)

            center_offset = offsets[-1] / 2.0 if offsets else 0.0
            for item, raw_y in zip(items, offsets):
                y_coords[item] = center_offset - raw_y

        # gentle vertical alignment passes (pulls connected nodes straight while keeping min gaps)
        for _pass in range(4):
            for layer_idx in sorted_layers[1:]:
                items = layer_nodes[layer_idx]
                desired = []
                for item in items:
                    neighbors = virtual_adj_in.get(item, []) + virtual_adj_out.get(item, [])
                    if neighbors:
                        avg_y = sum(y_coords[n] for n in neighbors) / len(neighbors)
                        desired.append(0.65 * avg_y + 0.35 * y_coords[item])
                    else:
                        desired.append(y_coords[item])

                # enforce descending order with minimum gap so nothing collides
                for idx in range(1, len(items)):
                    prev_is_dummy = isinstance(items[idx - 1], tuple)
                    curr_is_dummy = isinstance(items[idx], tuple)
                    min_gap = dummy_gap if (prev_is_dummy and curr_is_dummy) else (
                        1.35 if (prev_is_dummy or curr_is_dummy) else real_node_gap
                    )
                    if desired[idx] > desired[idx - 1] - min_gap:
                        desired[idx] = desired[idx - 1] - min_gap

                # re-center gently around zero
                mid_val = (desired[0] + desired[-1]) / 2.0 if desired else 0.0
                for item, new_y in zip(items, desired):
                    y_coords[item] = new_y - mid_val

        for layer_idx in sorted_layers:
            x_val = layer_idx * x_spacing
            for item in layer_nodes[layer_idx]:
                positions[item] = (x_val, y_coords[item])

        return {
            "positions": positions,
            "forward_routes": forward_routes,
            "back_arcs": back_arcs,
            "same_layer_arcs": same_layer_arcs,
        }

    def _port_offset(self, node, node_sizes, side):
        """return (dx, dy) anchor offset from node center to its edge port."""
        width, height, shape = node_sizes[node]
        if shape == "circle":
            radius = width / 2.0
            if side == "right":
                return (radius, 0.0)
            if side == "left":
                return (-radius, 0.0)
            if side == "top":
                return (0.0, radius)
            return (0.0, -radius)

        half_w = width / 2.0
        half_h = height / 2.0
        if side == "right":
            return (half_w, 0.0)
        if side == "left":
            return (-half_w, 0.0)
        if side == "top":
            return (0.0, half_h)
        return (0.0, -half_h)

    def _draw_forward_routes(self, axis, forward_routes, positions, node_sizes):
        """draw smooth cubic bezier curves connecting each forward edge through its waypoints."""
        exit_side = "right" if self._rankdir == "LR" else "bottom"
        enter_side = "left" if self._rankdir == "LR" else "top"

        for route in forward_routes:
            src_node = route[0]
            dst_node = route[-1]
            src_center = positions[src_node]
            dst_center = positions[dst_node]

            src_dx, src_dy = self._port_offset(src_node, node_sizes, exit_side)
            dst_dx, dst_dy = self._port_offset(dst_node, node_sizes, enter_side)

            points = [(src_center[0] + src_dx, src_center[1] + src_dy)]
            for mid_node in route[1:-1]:
                points.append(positions[mid_node])
            points.append((dst_center[0] + dst_dx, dst_center[1] + dst_dy))

            self._draw_smooth_polyline_arrow(
                axis=axis,
                points=points,
                color="#475569",
                linestyle="-",
                linewidth=1.25,
                alpha=0.88,
            )

    def _draw_same_layer_arcs(self, axis, same_layer_arcs, positions, node_sizes):
        """draw arcs connecting two nodes in the same layer with a gentle side curve."""
        for arc in same_layer_arcs:
            start = positions[arc.source]
            end = positions[arc.target]
            arrow = patches.FancyArrowPatch(
                start,
                end,
                connectionstyle="arc3,rad=0.35",
                arrowstyle="-|>,head_length=6.5,head_width=3.8",
                color="#64748B",
                linewidth=1.2,
                shrinkA=22,
                shrinkB=22,
                alpha=0.85,
                zorder=1,
            )
            axis.add_patch(arrow)

    def _draw_back_arcs(self, axis, back_arcs, positions, node_sizes, envelope):
        """route loop back-edges smoothly outside the main graph in staggered non-overlapping lanes."""
        if not back_arcs:
            return

        x_min, x_max, y_min, y_max = envelope
        sorted_back = sorted(
            back_arcs,
            key=lambda arc: abs(positions[arc.source][0] - positions[arc.target][0]),
        )

        # alternate top/bottom (or left/right in TB) lanes with staggered heights
        inner_y_top = max(p[1] for p in positions.values())
        inner_y_bottom = min(p[1] for p in positions.values())
        inner_x_left = min(p[0] for p in positions.values())
        inner_x_right = max(p[0] for p in positions.values())

        for index, arc in enumerate(sorted_back):
            src_pos = positions[arc.source]
            dst_pos = positions[arc.target]

            if arc.source == arc.target:
                # self-loop cleanly above node
                cx, cy = src_pos
                w, h, _ = node_sizes[arc.source]
                loop_h = h / 2.0 + 0.65
                pts = [
                    (cx + w * 0.25, cy + h / 2.0),
                    (cx + w * 0.45, cy + loop_h),
                    (cx - w * 0.45, cy + loop_h),
                    (cx - w * 0.25, cy + h / 2.0),
                ]
                self._draw_cubic_arrow(
                    axis=axis,
                    p0=pts[0],
                    p1=pts[1],
                    p2=pts[2],
                    p3=pts[3],
                    color="#D97706",
                    linestyle="--",
                    linewidth=1.25,
                )
                continue

            lane_rank = (index // 2) + 1
            use_upper = (index % 2 == 0)

            if self._rankdir == "LR":
                side = "top" if use_upper else "bottom"
                src_dx, src_dy = self._port_offset(arc.source, node_sizes, side)
                dst_dx, dst_dy = self._port_offset(arc.target, node_sizes, side)
                p0 = (src_pos[0] + src_dx, src_pos[1] + src_dy)
                p3 = (dst_pos[0] + dst_dx, dst_pos[1] + dst_dy)

                if use_upper:
                    lane_y = inner_y_top + 0.95 + (lane_rank - 1) * 0.42
                else:
                    lane_y = inner_y_bottom - 0.95 - (lane_rank - 1) * 0.42

                p1 = (p0[0], lane_y)
                p2 = (p3[0], lane_y)
            else:
                side = "right" if use_upper else "left"
                src_dx, src_dy = self._port_offset(arc.source, node_sizes, side)
                dst_dx, dst_dy = self._port_offset(arc.target, node_sizes, side)
                p0 = (src_pos[0] + src_dx, src_pos[1] + src_dy)
                p3 = (dst_pos[0] + dst_dx, dst_pos[1] + dst_dy)

                if use_upper:
                    lane_x = inner_x_right + 1.1 + (lane_rank - 1) * 0.45
                else:
                    lane_x = inner_x_left - 1.1 - (lane_rank - 1) * 0.45

                p1 = (lane_x, p0[1])
                p2 = (lane_x, p3[1])

            self._draw_cubic_arrow(
                axis=axis,
                p0=p0,
                p1=p1,
                p2=p2,
                p3=p3,
                color="#D97706",
                linestyle="--",
                linewidth=1.2,
            )

    def _draw_smooth_polyline_arrow(
        self,
        axis,
        points,
        color,
        linestyle="-",
        linewidth=1.25,
        alpha=0.88,
    ):
        """draw a smooth C1 cubic bezier curve through a sequence of waypoints with an arrowhead."""
        if len(points) < 2:
            return

        verts = [points[0]]
        codes = [Path.MOVETO]

        for idx in range(len(points) - 1):
            start = points[idx]
            end = points[idx + 1]
            if self._rankdir == "LR":
                mid_x = (start[0] + end[0]) / 2.0
                c1 = (mid_x, start[1])
                c2 = (mid_x, end[1])
            else:
                mid_y = (start[1] + end[1]) / 2.0
                c1 = (start[0], mid_y)
                c2 = (end[0], mid_y)

            verts.extend([c1, c2, end])
            codes.extend([Path.CURVE4, Path.CURVE4, Path.CURVE4])

        curve_path = Path(verts, codes)
        arrow_patch = patches.FancyArrowPatch(
            path=curve_path,
            arrowstyle="-|>,head_length=6.5,head_width=3.6",
            color=color,
            linestyle=linestyle,
            linewidth=linewidth,
            alpha=alpha,
            zorder=1,
        )
        axis.add_patch(arrow_patch)

    @staticmethod
    def _draw_cubic_arrow(axis, p0, p1, p2, p3, color, linestyle="--", linewidth=1.2):
        curve_path = Path(
            [p0, p1, p2, p3],
            [Path.MOVETO, Path.CURVE4, Path.CURVE4, Path.CURVE4],
        )
        arrow_patch = patches.FancyArrowPatch(
            path=curve_path,
            arrowstyle="-|>,head_length=6.5,head_width=3.6",
            color=color,
            linestyle=linestyle,
            linewidth=linewidth,
            alpha=0.82,
            zorder=1,
        )
        axis.add_patch(arrow_patch)

    @staticmethod
    def _draw_places(
        axis,
        places,
        positions,
        place_labels,
        initial_marking,
        final_marking,
        label_fontsize=7.6,
    ):
        for place in places:
            x_coord, y_coord = positions[place]
            init_tokens = initial_marking.get(place, 0)
            final_tokens = final_marking.get(place, 0)

            if init_tokens > 0:
                face_color = "#DCFCE7"
                edge_color = "#15803D"
                line_width = 2.4
            elif final_tokens > 0:
                face_color = "#FEE2E2"
                edge_color = "#B91C1C"
                line_width = 2.4
            else:
                face_color = "#FFFFFF"
                edge_color = "#334155"
                line_width = 1.6

            circle = patches.Circle(
                (x_coord, y_coord),
                radius=0.38,
                facecolor=face_color,
                edgecolor=edge_color,
                linewidth=line_width,
                zorder=4,
            )
            axis.add_patch(circle)

            if init_tokens > 0:
                token_label = "●" if init_tokens == 1 else str(init_tokens)
                axis.text(
                    x_coord,
                    y_coord,
                    token_label,
                    ha="center",
                    va="center",
                    fontsize=13,
                    fontweight="bold",
                    color="#15803D",
                    zorder=5,
                )
            elif final_tokens > 0:
                inner_circle = patches.Circle(
                    (x_coord, y_coord),
                    radius=0.25,
                    facecolor="none",
                    edgecolor="#B91C1C",
                    linewidth=1.4,
                    zorder=5,
                )
                axis.add_patch(inner_circle)
                axis.text(
                    x_coord,
                    y_coord,
                    "■",
                    ha="center",
                    va="center",
                    fontsize=8.5,
                    color="#B91C1C",
                    zorder=6,
                )

            label_text = place_labels.get(place, str(place.name))
            axis.text(
                x_coord,
                y_coord - 0.52,
                label_text,
                ha="center",
                va="top",
                fontsize=label_fontsize,
                fontweight="medium",
                color="#475569",
                bbox=dict(boxstyle="round,pad=0.12", facecolor="white", edgecolor="none", alpha=0.85),
                zorder=5,
            )

    @staticmethod
    def _draw_transitions(axis, transitions, positions, node_sizes, label_fontsize=8.2):
        for transition in transitions:
            x_coord, y_coord = positions[transition]
            width, height, shape = node_sizes[transition]

            if shape == "tau":
                rect = patches.FancyBboxPatch(
                    (x_coord - width / 2, y_coord - height / 2),
                    width,
                    height,
                    boxstyle="round,pad=0.02,rounding_size=0.06",
                    facecolor="#1E293B",
                    edgecolor="#0F172A",
                    linewidth=1.3,
                    zorder=4,
                )
                axis.add_patch(rect)
            else:
                wrapped_label = textwrap.fill(str(transition.label), width=15)

                # soft shadow for visual depth and clarity
                shadow = patches.FancyBboxPatch(
                    (x_coord - width / 2 + 0.05, y_coord - height / 2 - 0.05),
                    width,
                    height,
                    boxstyle="round,pad=0.04,rounding_size=0.12",
                    facecolor="#CBD5E1",
                    edgecolor="none",
                    alpha=0.55,
                    zorder=3,
                )
                axis.add_patch(shadow)

                rect = patches.FancyBboxPatch(
                    (x_coord - width / 2, y_coord - height / 2),
                    width,
                    height,
                    boxstyle="round,pad=0.04,rounding_size=0.12",
                    facecolor="#EFF6FF",
                    edgecolor="#1D4ED8",
                    linewidth=1.5,
                    zorder=4,
                )
                axis.add_patch(rect)
                axis.text(
                    x_coord,
                    y_coord,
                    wrapped_label,
                    ha="center",
                    va="center",
                    fontsize=label_fontsize,
                    fontweight="semibold",
                    color="#0F172A",
                    zorder=5,
                )

    @staticmethod
    def _add_legend(axis):
        legend_items = [
            patches.Patch(facecolor="#DCFCE7", edgecolor="#15803D", label="Initial Marking (im)"),
            patches.Patch(facecolor="#FEE2E2", edgecolor="#B91C1C", label="Final Marking (fm)"),
            patches.Patch(facecolor="#FFFFFF", edgecolor="#334155", label="Place"),
            patches.Patch(facecolor="#EFF6FF", edgecolor="#1D4ED8", label="Activity Transition"),
            patches.Patch(facecolor="#1E293B", edgecolor="#0F172A", label="Silent Transition (tau)"),
            patches.Patch(facecolor="#FEF3C7", edgecolor="#D97706", linestyle="--", label="Loop / Back-Edge"),
        ]
        axis.legend(
            handles=legend_items,
            loc="lower center",
            bbox_to_anchor=(0.5, -0.06),
            ncol=6,
            frameon=True,
            facecolor="white",
            edgecolor="#CBD5E1",
            fontsize=8.5,
        )


class PetriNetRendererFactory:
    """selects the best available Petri net renderer polymorphically."""

    # methods
    @staticmethod
    def create_renderer(preferred="auto", rankdir="LR"):
        graphviz_renderer = GraphvizPetriNetRenderer(rankdir=rankdir)
        matplotlib_renderer = MatplotlibPetriNetRenderer(rankdir=rankdir)

        if preferred == "graphviz":
            if graphviz_renderer.is_available():
                return graphviz_renderer
            return matplotlib_renderer

        if preferred == "matplotlib":
            return matplotlib_renderer

        # auto mode: prefer pm4py graphviz when installed, else use built-in layered renderer
        if graphviz_renderer.is_available():
            return graphviz_renderer
        return matplotlib_renderer

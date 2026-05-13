import streamlit as st
import folium
import streamlit.components.v1 as components
import pandas as pd
import ast
import math
import colorsys

# ==========================================
# 1. PAGE CONFIGURATION & INDESTRUCTIBLE CSS
# ==========================================
st.set_page_config(page_title="Path Selection Visualizer", layout="wide")

st.markdown("""
<style>
    /* EXTERNAL SCROLL-JUMP KILLER */
    html, body, [data-testid="stAppViewContainer"], [data-testid="stMain"], .main, .block-container, .stHtml {
        overflow: hidden !important;
        padding: 0 !important;
        margin: 0 !important;
        max-width: 100% !important;
        height: 100vh !important;
        width: 100vw !important;
    }
    
    /* TOP NAVIGATION BAR */
    header[data-testid="stHeader"] { 
        background-color: #1e2129 !important; 
        height: 65px !important;
        border-bottom: 3px solid #007bff !important;
        box-shadow: 0px 2px 10px rgba(0,0,0,0.5) !important;
        z-index: 999998 !important;
    }
    
    header[data-testid="stHeader"]::before {
        content: "🗺️ Candidate Path Visualizer";
        position: absolute;
        top: 15px;
        left: 60px; 
        color: white;
        font-size: 22px;
        font-weight: 800;
        font-family: sans-serif;
    }
    
    div[data-testid="stDecoration"], div[data-testid="stAppToolbar"] { display: none !important; }
    footer { display: none !important; }

    /* SIDEBAR TOGGLE */
    [data-testid="collapsedControl"] {
        pointer-events: auto !important; 
        position: fixed !important;
        top: 80px !important; 
        left: 20px !important;
        background-color: #2b303b !important;
        border: 2px solid #007bff !important;
        border-radius: 6px !important;
        padding: 6px !important;
        z-index: 9999999 !important;
    }
    [data-testid="collapsedControl"] svg { fill: grey !important; }

    /* MAP SETTINGS */
    iframe[title="streamlit_components.v1.components.html"] {
        position: fixed !important;
        top: 65px !important; 
        left: 0 !important;
        width: 100vw !important;
        height: calc(100vh - 65px) !important; 
        z-index: 1 !important;
        border: none !important;
    }
</style>
""", unsafe_allow_html=True)

# ==========================================
# 2. DATA LOADING & PARSING
# ==========================================
@st.cache_data
def load_data(paths_file, coords_file, travel_file):
    try:
        # Load Paths and Coordinates
        df_paths = pd.read_csv(paths_file)
        df_coords = pd.read_csv(coords_file, index_col=0)
        coords = {str(idx): (float(row.iloc[0]), float(row.iloc[1])) for idx, row in df_coords.iterrows()}
        
        # Load Travel Times Matrix for leg breakdowns and direct times
        df_travel = pd.read_csv(travel_file, index_col=0)
        travel_times = {}
        for o in df_travel.index:
            for d in df_travel.columns:
                o_str, d_str = str(o).strip(), str(d).strip()
                travel_times[(o_str, d_str)] = float(df_travel.loc[o, d])

        # Safely parse the stringified lists into actual Python lists
        def parse_list(val):
            if isinstance(val, str):
                try: return ast.literal_eval(val)
                except: return []
            return val

        df_paths['Routes_Taken_Names'] = df_paths['Routes_Taken_Names'].apply(parse_list)
        if 'Transshipment_Locations' in df_paths.columns:
            df_paths['Transshipment_Locations'] = df_paths['Transshipment_Locations'].apply(parse_list)
            
        df_paths['Path_List'] = df_paths['Path_Cities'].apply(lambda x: [c.strip() for c in str(x).split('->')])
        
        # Generate a unique color for every unique route name in the entire dataset
        unique_routes = set()
        for routes in df_paths['Routes_Taken_Names']:
            unique_routes.update(routes)
            
        color_map = {}
        for i, route in enumerate(list(unique_routes)):
            # Generate bold, distinct colors using the Golden Ratio
            hue = (i * 0.618034) % 1.0
            r, g, b = colorsys.hls_to_rgb(hue, 0.45, 0.9)
            color_map[route] = '#{:02x}{:02x}{:02x}'.format(int(r*255), int(g*255), int(b*255))
            
        return df_paths, coords, travel_times, color_map, "Success"
    except Exception as e:
        return None, None, None, None, f"Error: {str(e)}"

# ==========================================
# 3. SIDEBAR CONTROLS
# ==========================================
with st.sidebar:
    st.title("⚙️ Configuration")
    
    with st.expander("📁 1. Load Datasets", expanded=st.session_state.get("files_loaded", False) == False):
        paths_file = st.text_input("Generated Paths CSV", "10_city_feasible_paths.csv")
        coords_file = st.text_input("Coordinates CSV", "10_city_Coordinates.csv")
        travel_file = st.text_input("Travel Time CSV", "10_city_Travel_Time.csv")
        load_btn = st.button("Load Data", use_container_width=True, type="primary")

    if load_btn:
        st.session_state.files_loaded = True
        
    if st.session_state.get("files_loaded", False):
        df_paths, coords, travel_times, color_map, status = load_data(paths_file, coords_file, travel_file)
        
        if status != "Success":
            st.error(status)
        else:
            st.header("🎯 2. Select Journey")
            
            # Create unique Origin-Destination pairs
            df_paths['OD_Pair'] = df_paths['Origin'] + " ➔ " + df_paths['Destination']
            unique_ods = sorted(df_paths['OD_Pair'].unique())
            
            selected_od = st.selectbox("Origin ➔ Destination", unique_ods)
            
            # Filter paths down to only the selected O-D pair
            filtered_df = df_paths[df_paths['OD_Pair'] == selected_od].reset_index(drop=True)
            
            # Create a readable label for each path option (Updated to "days")
            path_options = []
            for idx, row in filtered_df.iterrows():
                time = row['Total_Travel_Time']
                transships = row.get('Transshipment_Count', 0)
                label = f"Option {idx + 1} | ⏱️ {time:.2f} days | 🔄 {transships} Transfers"
                path_options.append(label)
            
            if not path_options:
                st.warning("No paths found for this OD pair.")
            else:
                selected_path_label = st.selectbox("Select Path to View", path_options)
                selected_idx = path_options.index(selected_path_label)
                active_path_data = filtered_df.iloc[selected_idx]

# ==========================================
# 4. MAP RENDERING & CASING ENGINE
# ==========================================
def get_bezier_curve(p1, p2, offset=0.15):
    d_lat, d_lon = p2[0]-p1[0], p2[1]-p1[1]
    length = math.sqrt(d_lat**2 + d_lon**2)
    if length == 0: return [p1] * 50
    eff = (offset * length) / length
    c_lat, c_lon = (p1[0]+p2[0])/2 + d_lon*eff, (p1[1]+p2[1])/2 + -d_lat*eff
    return [(((1-t/49)**2)*p1[0] + 2*(1-t/49)*(t/49)*c_lat + ((t/49)**2)*p2[0], ((1-t/49)**2)*p1[1] + 2*(1-t/49)*(t/49)*c_lon + ((t/49)**2)*p2[1]) for t in range(50)]

def get_arrowhead(p_prev, p_mid, length=0.45, angle=30, indent=0.55):
    avg_lat = math.radians((p_prev[0]+p_mid[0])/2)
    d_lon = (p_mid[1]-p_prev[1]) * math.cos(avg_lat)
    d_lat = p_mid[0]-p_prev[0]
    h = math.atan2(d_lat, d_lon)
    return [p_mid, 
            (p_mid[0]+length*math.sin(h+math.pi+math.radians(angle)), p_mid[1]+(length*math.cos(h+math.pi+math.radians(angle)))/math.cos(avg_lat)), 
            (p_mid[0]+(length*indent)*math.sin(h+math.pi), p_mid[1]+((length*indent)*math.cos(h+math.pi))/math.cos(avg_lat)), 
            (p_mid[0]+length*math.sin(h+math.pi-math.radians(angle)), p_mid[1]+(length*math.cos(h+math.pi-math.radians(angle)))/math.cos(avg_lat))]

if not st.session_state.get("files_loaded", False) or 'active_path_data' not in locals():
    m = folium.Map(location=[21.0, 78.0], zoom_start=5.5, tiles="CartoDB positron")
    html = m.get_root().render().replace("</body>", "<style>html,body{overflow:hidden !important;}</style></body>")
    components.html(html, height=1000)
else:
    path_nodes = active_path_data['Path_List']
    routes_taken = active_path_data['Routes_Taken_Names']
    
    lats = [coords[n][0] for n in path_nodes if n in coords]
    lons = [coords[n][1] for n in path_nodes if n in coords]
    center_lat = sum(lats) / len(lats) if lats else 21.0
    center_lon = sum(lons) / len(lons) if lons else 78.0

    m = folium.Map(location=[center_lat, center_lon], zoom_start=5.5, tiles="CartoDB positron")

    # 1. DRAW ALL CITIES (Global Visibility)
    for city, coord in coords.items():
        is_active = city in path_nodes
        rad = 8 if is_active else 5
        col = "black" if is_active else "#666666"
        f_col = "white" if is_active else "#dddddd"
        z_off = 1000 if is_active else 0
        
        folium.CircleMarker(location=coord, radius=rad, color=col, fill=True, fill_color=f_col, fill_opacity=1, weight=3, z_index_offset=z_off).add_to(m)
        folium.Marker(location=coord, icon=folium.DivIcon(html=f'<div style="font-size: 11pt; font-family: sans-serif; font-weight: bold; color: {col}; transform: translate(15px, -12px); text-shadow: 2px 2px 4px white;">{city}</div>')).add_to(m)

    active_route_legs = set()
    for i in range(len(path_nodes) - 1):
        if i < len(routes_taken):
            active_route_legs.add((path_nodes[i], path_nodes[i+1], routes_taken[i]))

    # 2. DRAW THE GHOST CYCLES (Dotted Lines)
    drawn_dotted_legs = set()
    for route_name in set(routes_taken):
        color = color_map.get(route_name, "#ff0000")
        cycle_nodes = route_name.split('-') 
        
        for j in range(len(cycle_nodes) - 1):
            u, v = cycle_nodes[j], cycle_nodes[j+1]
            if (u, v, route_name) not in active_route_legs:
                if u in coords and v in coords:
                    leg_key = (u, v, route_name)
                    if leg_key not in drawn_dotted_legs:
                        curve = get_bezier_curve(coords[u], coords[v], offset=0.1)
                        folium.PolyLine(curve, color=color, weight=3, opacity=0.7, dash_array='8, 8').add_to(m)
                        arrow = get_arrowhead(curve[24], curve[25], length=0.3)
                        folium.Polygon(arrow, color=color, weight=1, fill=True, fill_color=color, fill_opacity=0.7).add_to(m)
                        drawn_dotted_legs.add(leg_key)

    # 3. DRAW THE ACTIVE PATH (Solid Casings)
    drawn_routes = set()
    
    # Calculate Times for the HUD breakdown (Updated to "days")
    orig_city, dest_city = active_path_data['Origin'], active_path_data['Destination']
    direct_time = travel_times.get((orig_city, dest_city), None)
    direct_time_str = f"{direct_time:.2f} days" if direct_time is not None else "N/A"
    
    # Color-Coded Mathematical Breakdown
    leg_times_breakdown = []
    for i in range(len(path_nodes) - 1):
        u, v = path_nodes[i], path_nodes[i+1]
        time_for_leg = travel_times.get((u, v), 0.0)
        
        # Grab the route color for this specific leg
        route_name = routes_taken[i] if i < len(routes_taken) else None
        leg_color = color_map.get(route_name, "#333") if route_name else "#333"
        
        # Format the number with its specific route color
        leg_times_breakdown.append(f"<span style='color:{leg_color}; font-weight:bold;'>{time_for_leg:.2f}</span>")
        
    math_breakdown_str = " <span style='color:#777; font-weight:normal;'>+</span> ".join(leg_times_breakdown) + f" <span style='color:#777; font-weight:normal;'>=</span> <b style='color:#111;'>{active_path_data['Total_Travel_Time']:.2f}</b>"

    # LOWER LEFT HUD (Moved up to 200px)
    legend_html = '<div style="position: fixed; bottom: 200px; left: 80px; z-index: 9999; background: rgba(255,255,255,0.95); padding: 15px; border-radius: 8px; box-shadow: 0 4px 15px rgba(0,0,0,0.2); font-family: sans-serif; border: 1px solid #ccc;">'
    legend_html += f'<h4 style="margin-top:0; margin-bottom:10px; border-bottom:2px solid #007bff; padding-bottom:5px;">{active_path_data["OD_Pair"]}</h4>'
    
    legend_html += f'<div style="font-size:13px; margin-bottom: 5px; color: #333;"><b>Direct Route Time:</b> {direct_time_str}</div>'
    legend_html += f'<div style="font-size:13px; margin-bottom: 12px; color: #333;"><b>Current Path Time:</b><br><span style="font-family: monospace; font-size:14px;">{math_breakdown_str}</span></div>'
    
    legend_html += '<ul style="list-style:none; padding:0; margin:0; font-size:13px;">'

    for i in range(len(path_nodes) - 1):
        u, v = path_nodes[i], path_nodes[i+1]
        if u not in coords or v not in coords or i >= len(routes_taken): continue
            
        route_name = routes_taken[i]
        color = color_map.get(route_name, "#ff0000")
        
        if route_name not in drawn_routes:
            legend_html += f'<li style="margin-bottom:6px; display:flex; align-items:center;"><span style="background-color:{color}; width:16px; height:16px; display:inline-block; border-radius:3px; margin-right:8px; border:1px solid #333;"></span><b>{route_name}</b></li>'
            drawn_routes.add(route_name)
        
        curve = get_bezier_curve(coords[u], coords[v], offset=0.1)
        
        folium.PolyLine(curve, color='black', weight=10, opacity=0.9, line_join='round').add_to(m)
        folium.PolyLine(curve, color='white', weight=6, opacity=1.0, line_join='round').add_to(m)
        folium.PolyLine(curve, color=color, weight=3, opacity=1.0, line_join='round').add_to(m)
        
        arrow = get_arrowhead(curve[24], curve[25], length=0.4)
        folium.Polygon(arrow, color='black', weight=2, fill=True, fill_color=color, fill_opacity=1.0).add_to(m)

    legend_html += '</ul></div>'
    
    # 4. BUILD TOP-RIGHT HUD (Path Details)
    routes_html = "".join([f"<li style='margin-bottom:6px;'><span style='background-color:{color_map.get(r, '#000')}; width:12px; height:12px; display:inline-block; border-radius:50%; margin-right:8px; vertical-align:middle;'></span><span style='vertical-align:middle;'>{r}</span></li>" for r in set(routes_taken)])
    
    trans_list = active_path_data.get('Transshipment_Locations', [])
    if isinstance(trans_list, list) and len(trans_list) > 0:
        trans_str = ", ".join(trans_list)
    else:
        trans_str = "None (Direct/Continuous)"
        
    hud_html = f'''
    <div style="position: fixed; top: 85px; right: 20px; z-index: 9999; background: rgba(255,255,255,0.95); padding: 15px; border-radius: 8px; box-shadow: 0 4px 15px rgba(0,0,0,0.2); font-family: sans-serif; border: 1px solid #ccc; width: auto; min-width: 250px;">
        <h5 style="margin-top:0; border-bottom:2px solid #333; padding-bottom:5px; margin-bottom: 12px;">Path Breakdown</h5>
        <div style="font-size: 13px; font-weight: bold; margin-bottom: 6px;">Routes Included:</div>
        <ul style="list-style:none; padding:0; margin:0; font-size:12px; margin-bottom: 15px;">
            {routes_html}
        </ul>
        <div style="font-size: 13px; font-weight: bold; margin-bottom: 4px;">Transshipment Points:</div>
        <div style="font-size: 12px; color: #d9534f; font-weight: bold;">🔄 {trans_str}</div>
    </div>
    '''

    final_html = m.get_root().render().replace("</body>", f"{hud_html}{legend_html}<style>html,body{{overflow:hidden !important;}} .leaflet-top.leaflet-left {{ top: auto !important; bottom: 30px !important; }}</style></body>")
    components.html(final_html, height=1000)
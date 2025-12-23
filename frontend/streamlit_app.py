# streamlit_app.py
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
from datetime import datetime
import json

st.set_page_config(
    page_title="Exam Schedule Platform",
    page_icon="📚",
    layout="wide"
)

# API URL
API_URL = "http://localhost:5000/api"

# Initialize session state
if 'schedule_generated' not in st.session_state:
    st.session_state.schedule_generated = False

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        color: #1E3A8A;
        text-align: center;
        margin-bottom: 2rem;
    }
    .metric-card {
        background-color: #F3F4F6;
        padding: 1rem;
        border-radius: 10px;
        border-left: 5px solid #3B82F6;
    }
    .success-card {
        border-left: 5px solid #10B981;
    }
    .warning-card {
        border-left: 5px solid #F59E0B;
    }
    .error-card {
        border-left: 5px solid #EF4444;
    }
</style>
""", unsafe_allow_html=True)

# Sidebar
with st.sidebar:
    st.title("📊 Navigation")
    page = st.radio(
        "Go to",
        ["Dashboard", "Schedule Generation", "Exam Schedule", 
         "Student View", "Conflict Report", "Statistics"]
    )
    
    st.divider()
    
    st.subheader("Filters")
    department_filter = st.selectbox(
        "Department",
        ["All"] + ["Informatique", "Mathématiques", "Physique", 
                   "Chimie", "Biologie", "Économie", "Droit"]
    )
    
    date_filter = st.date_input("Date", value=None)

# Main content
if page == "Dashboard":
    st.markdown('<h1 class="main-header">📚 University Exam Schedule Platform</h1>', unsafe_allow_html=True)
    
    # Fetch stats
    try:
        response = requests.get(f"{API_URL}/stats")
        stats = response.json()
        
        # Metrics
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("Total Students", f"{stats['total_students']:,}")
        
        with col2:
            st.metric("Professors", stats['total_professors'])
        
        with col3:
            st.metric("Modules", stats['total_modules'])
        
        with col4:
            st.metric("Scheduled Exams", stats['scheduled_exams'])
        
        st.divider()
        
        # Room utilization
        col1, col2 = st.columns(2)
        
        with col1:
            fig = go.Figure(go.Indicator(
                mode = "gauge+number",
                value = stats.get('utilization_rate', 0),
                title = {'text': "Room Utilization %"},
                gauge = {
                    'axis': {'range': [0, 100]},
                    'bar': {'color': "darkblue"},
                    'steps': [
                        {'range': [0, 50], 'color': "lightgray"},
                        {'range': [50, 80], 'color': "gray"},
                        {'range': [80, 100], 'color': "darkgray"}
                    ]
                }
            ))
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            # Department exam distribution
            dept_data = pd.DataFrame(stats['department_stats'])
            if not dept_data.empty:
                fig = px.bar(
                    dept_data, 
                    x='nom', 
                    y='exam_count',
                    title="Exams per Department",
                    labels={'nom': 'Department', 'exam_count': 'Exam Count'}
                )
                st.plotly_chart(fig, use_container_width=True)
        
        # Recent activity
        st.subheader("📈 Recent Activity")
        
        # Fetch recent exams
        response = requests.get(f"{API_URL}/exams")
        exams = response.json()
        
        if exams:
            exams_df = pd.DataFrame(exams)
            exams_df['date_heure'] = pd.to_datetime(exams_df['date_heure'])
            
            # Group by date
            daily_exams = exams_df.groupby(exams_df['date_heure'].dt.date).size()
            
            fig = px.line(
                x=daily_exams.index,
                y=daily_exams.values,
                title="Exams per Day",
                labels={'x': 'Date', 'y': 'Number of Exams'}
            )
            st.plotly_chart(fig, use_container_width=True)
            
            # Upcoming exams
            st.subheader("📅 Upcoming Exams (Next 7 Days)")
            today = datetime.now().date()
            next_week = pd.Timestamp(today) + pd.Timedelta(days=7)
            
            upcoming = exams_df[
                (exams_df['date_heure'].dt.date >= today) & 
                (exams_df['date_heure'].dt.date <= next_week.date())
            ].sort_values('date_heure')
            
            if not upcoming.empty:
                st.dataframe(
                    upcoming[['date_heure', 'module_code', 'module_nom', 'salle_nom', 'prof_nom']].head(10),
                    use_container_width=True
                )
            else:
                st.info("No upcoming exams scheduled")
        
    except Exception as e:
        st.error(f"Error loading dashboard: {str(e)}")

elif page == "Schedule Generation":
    st.title("🔄 Generate Exam Schedule")
    
    st.warning("⚠️ This will clear existing schedule and generate a new one")
    
    col1, col2 = st.columns(2)
    
    with col1:
        if st.button("🚀 Generate New Schedule", type="primary", use_container_width=True):
            with st.spinner("Generating schedule... This may take a few minutes"):
                try:
                    response = requests.post(f"{API_URL}/schedule/generate")
                    result = response.json()
                    
                    if result['success']:
                        st.session_state.schedule_generated = True
                        st.success("✅ Schedule generated successfully!")
                        
                        # Show results
                        st.metric("Generation Time", f"{result['duration']:.2f}s")
                        st.metric("Exams Scheduled", f"{result['scheduled']}/{result['total']}")
                        st.metric("Coverage", result['coverage'])
                        
                        # Show conflicts
                        st.subheader("⚠️ Conflicts Detected")
                        if result['conflicts']:
                            for conflict_type, count in result['conflicts']:
                                st.write(f"- {conflict_type}: {count}")
                        else:
                            st.success("No conflicts detected!")
                    else:
                        st.error(f"Generation failed: {result['error']}")
                
                except Exception as e:
                    st.error(f"Error: {str(e)}")
    
    with col2:
        if st.button("⚖️ Balance Surveillance", use_container_width=True):
            st.info("Balancing feature would be implemented here")
    
    st.divider()
    
    # Quick stats
    try:
        response = requests.get(f"{API_URL}/stats")
        stats = response.json()
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric("Total Rooms", stats.get('total_rooms', 0))
        
        with col2:
            st.metric("Used Rooms", stats.get('used_rooms', 0))
        
        with col3:
            st.metric("Utilization", f"{stats.get('utilization_rate', 0)}%")
    
    except:
        pass

elif page == "Exam Schedule":
    st.title("📅 Exam Schedule")
    
    # Filters
    col1, col2 = st.columns(2)
    
    with col1:
        view_type = st.selectbox("View", ["All Exams", "By Department", "By Room"])
    
    with col2:
        if view_type == "By Department" and department_filter != "All":
            st.info(f"Showing exams for: {department_filter}")
    
    # Fetch exams
    try:
        params = {}
        if department_filter != "All":
            # Convert department name to ID
            dept_mapping = {
                "Informatique": 1, "Mathématiques": 2, "Physique": 3,
                "Chimie": 4, "Biologie": 5, "Économie": 6, "Droit": 7
            }
            params['department'] = dept_mapping.get(department_filter)
        
        if date_filter:
            params['date'] = str(date_filter)
        
        response = requests.get(f"{API_URL}/exams", params=params)
        exams = response.json()
        
        if exams:
            exams_df = pd.DataFrame(exams)
            
            # Convert datetime
            exams_df['date_heure'] = pd.to_datetime(exams_df['date_heure'])
            exams_df['date'] = exams_df['date_heure'].dt.date
            exams_df['time'] = exams_df['date_heure'].dt.strftime('%H:%M')
            
            # Display
            if view_type == "All Exams":
                st.dataframe(
                    exams_df[['date', 'time', 'module_code', 'module_nom', 
                             'salle_nom', 'prof_nom', 'departement']],
                    use_container_width=True
                )
            
            elif view_type == "By Room":
                # Group by room
                room_selected = st.selectbox("Select Room", sorted(exams_df['salle_nom'].unique()))
                room_exams = exams_df[exams_df['salle_nom'] == room_selected]
                
                if not room_exams.empty:
                    st.dataframe(
                        room_exams[['date', 'time', 'module_code', 'module_nom', 'prof_nom']],
                        use_container_width=True
                    )
                    
                    # Room calendar view
                    st.subheader(f"📅 Room Calendar: {room_selected}")
                    
                    # Create calendar view
                    room_exams['day'] = room_exams['date_heure'].dt.day_name()
                    
                    fig = px.timeline(
                        room_exams,
                        x_start="date_heure",
                        x_end=room_exams['date_heure'] + pd.to_timedelta(room_exams['duree_minutes'], unit='m'),
                        y="date",
                        color="departement",
                        hover_name="module_nom",
                        title=f"Schedule for {room_selected}"
                    )
                    st.plotly_chart(fig, use_container_width=True)
            
            # Export option
            st.download_button(
                "📥 Export to CSV",
                data=exams_df.to_csv(index=False),
                file_name="exam_schedule.csv",
                mime="text/csv"
            )
        
        else:
            st.info("No exams scheduled yet. Generate a schedule first.")
    
    except Exception as e:
        st.error(f"Error loading schedule: {str(e)}")

elif page == "Student View":
    st.title("👨‍🎓 Student Schedule")
    
    # Student selector
    student_id = st.number_input("Enter Student ID", min_value=1, max_value=13000, value=1)
    
    if st.button("Load Student Schedule"):
        with st.spinner("Loading schedule..."):
            try:
                response = requests.get(f"{API_URL}/student/{student_id}/schedule")
                data = response.json()
                
                if data:
                    # Student info
                    st.subheader(f"Student: {data['student']['prenom']} {data['student']['nom']}")
                    
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.write(f"**Formation:** {data['student']['formation']}")
                    with col2:
                        st.write(f"**Department:** {data['student']['departement']}")
                    with col3:
                        st.write(f"**Exams:** {data['exam_count']}")
                    
                    # Schedule
                    if data['schedule']:
                        schedule_df = pd.DataFrame(data['schedule'])
                        schedule_df['date_heure'] = pd.to_datetime(schedule_df['date_heure'])
                        schedule_df['date'] = schedule_df['date_heure'].dt.date
                        schedule_df['time'] = schedule_df['date_heure'].dt.strftime('%H:%M')
                        
                        st.dataframe(
                            schedule_df[['date', 'time', 'module_code', 'module_nom', 'salle', 'prof_nom']],
                            use_container_width=True
                        )
                        
                        # Check for conflicts (more than 1 exam per day)
                        daily_exams = schedule_df.groupby('date').size()
                        conflicts = daily_exams[daily_exams > 1]
                        
                        if not conflicts.empty:
                            st.error("⚠️ This student has multiple exams on the same day!")
                            for date, count in conflicts.items():
                                st.write(f"- {date}: {count} exams")
                    else:
                        st.info("No exams scheduled for this student")
                
                else:
                    st.error("Student not found")
            
            except Exception as e:
                st.error(f"Error: {str(e)}")

elif page == "Conflict Report":
    st.title("⚠️ Conflict Report")
    
    if st.button("Run Conflict Detection"):
        with st.spinner("Detecting conflicts..."):
            try:
                response = requests.get(f"{API_URL}/conflicts")
                conflicts = response.json()
                
                if conflicts:
                    st.error("Conflicts detected!")
                    
                    for conflict_type, count in conflicts:
                        with st.container():
                            if count > 0:
                                st.markdown(f"""
                                <div class='metric-card error-card'>
                                    <h4>{conflict_type}</h4>
                                    <h2>{count}</h2>
                                </div>
                                """, unsafe_allow_html=True)
                            else:
                                st.markdown(f"""
                                <div class='metric-card success-card'>
                                    <h4>{conflict_type}</h4>
                                    <h2>{count}</h2>
                                </div>
                                """, unsafe_allow_html=True)
                else:
                    st.success("✅ No conflicts detected!")
            
            except Exception as e:
                st.error(f"Error: {str(e)}")

elif page == "Statistics":
    st.title("📊 Advanced Statistics")
    
    try:
        response = requests.get(f"{API_URL}/stats")
        stats = response.json()
        
        # Department statistics
        st.subheader("Department Statistics")
        
        if 'department_stats' in stats:
            dept_df = pd.DataFrame(stats['department_stats'])
            
            col1, col2 = st.columns(2)
            
            with col1:
                fig = px.pie(
                    dept_df,
                    values='exam_count',
                    names='nom',
                    title="Exam Distribution by Department"
                )
                st.plotly_chart(fig, use_container_width=True)
            
            with col2:
                fig = px.bar(
                    dept_df,
                    x='nom',
                    y=['exam_count', 'module_count', 'prof_count'],
                    title="Department Resources",
                    barmode='group'
                )
                st.plotly_chart(fig, use_container_width=True)
        
        # Room usage statistics
        st.subheader("Room Usage Analysis")
        
        # Fetch exams for room analysis
        response = requests.get(f"{API_URL}/exams")
        exams = response.json()
        
        if exams:
            exams_df = pd.DataFrame(exams)
            
            # Room type usage
            room_usage = exams_df.groupby('salle_type').size().reset_index(name='count')
            
            fig = px.bar(
                room_usage,
                x='salle_type',
                y='count',
                title="Exams per Room Type",
                color='salle_type'
            )
            st.plotly_chart(fig, use_container_width=True)
            
            # Time distribution
            exams_df['date_heure'] = pd.to_datetime(exams_df['date_heure'])
            exams_df['hour'] = exams_df['date_heure'].dt.hour
            
            hour_dist = exams_df.groupby('hour').size().reset_index(name='count')
            
            fig = px.line(
                hour_dist,
                x='hour',
                y='count',
                title="Exam Distribution by Hour of Day",
                markers=True
            )
            st.plotly_chart(fig, use_container_width=True)
    
    except Exception as e:
        st.error(f"Error loading statistics: {str(e)}")

# Footer
st.divider()
st.caption("📚 University Exam Schedule Platform - Generated in less than 45 seconds | 13,000+ Students | 200+ Formations")
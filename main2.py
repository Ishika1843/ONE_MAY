"""
main.py — FastAPI backend for the Call Center Monitoring System (CCMS)
Run with: uvicorn main:app --reload
"""
import json
import os
import httpx
import time  # used for inter-topic throttle delays
from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse
from pydantic import BaseModel
from typing import Optional, List
import agents
import upload
import video_generator
import shutil
import glob

# ──────────────────────────────────────────────
# Disk persistence for uploaded training files
# ──────────────────────────────────────────────
UPLOADS_FILE = os.path.join(os.path.dirname(__file__), "uploaded_files.json")
STUDY_MATERIAL_FILE = os.path.join(os.path.dirname(__file__), "study_material.json")

# ──────────────────────────────────────────────
# Channel-Based Video Distribution
# ──────────────────────────────────────────────
CHANNEL_VIDEOS_FILE = os.path.join(os.path.dirname(__file__), "channel_videos.json")

# ──────────────────────────────────────────────
# Lead Profile Generation & Management
# ──────────────────────────────────────────────
LEADS_FILE = os.path.join(os.path.dirname(__file__), "leads.json")
LEAD_ALLOCATION_FILE = os.path.join(os.path.dirname(__file__), "lead_allocation.json")

import random

def generate_lead_profiles(count: int = 25) -> list:
    """Generate realistic lead profiles with EPFO, CIBIL, Vahan, Age, GST data."""
    leads = []
    first_names = ["Rajesh", "Priya", "Amit", "Sneha", "Vikram", "Anita", "Rahul", "Pooja", "Suresh", "Kavita", 
                   "Deepak", "Meera", "Arun", "Neha", "Sanjay", "Rina", "Vijay", "Sunita", "Manish", "Divya",
                   "Ravi", "Shweta", "Ajay", "Kiran", "Dinesh"]
    last_names = ["Sharma", "Patel", "Singh", "Gupta", "Kumar", "Verma", "Reddy", "Chopra", "Mehta", "Das",
                  "Jain", "Saxena", "Roy", "Nair", "Iyer", "Pillai", "Bose", "Mukherjee", "Chatterjee", "Sen"]
    
    for i in range(count):
        # Generate realistic Indian phone number (first 4 digits visible)
        phone_prefix = random.choice(["9876", "9875", "9874", "9873", "9872", "9871", "9870", "9869", "9868", "9867"])
        masked_phone = f"{phone_prefix}XXXXXX"
        
        # Age with realistic distribution (25-60)
        age = random.randint(25, 60)
        
        # EPFO status (correlated with age)
        if age < 30:
            epfo_status = random.choice(["Not Registered", "Registered - Low Balance"])
        elif age < 45:
            epfo_status = random.choice(["Registered - Low Balance", "Registered - Medium Balance", "Registered - High Balance"])
        else:
            epfo_status = random.choice(["Registered - Medium Balance", "Registered - High Balance", "Near Retirement"])
        
        # CIBIL score (correlated with EPFO and GST)
        if epfo_status == "Not Registered":
            cibil_base = random.randint(550, 650)
        elif "High Balance" in epfo_status or "Near Retirement" in epfo_status:
            cibil_base = random.randint(700, 800)
        else:
            cibil_base = random.randint(600, 750)
        cibil_score = min(850, cibil_base + random.randint(-20, 20))
        
        # Vahan (vehicle ownership) - correlated with income/CIBIL
        if cibil_score > 750:
            vahan_status = random.choice(["2-Wheeler + 4-Wheeler", "4-Wheeler Only", "Multiple Vehicles"])
        elif cibil_score > 650:
            vahan_status = random.choice(["2-Wheeler Only", "2-Wheeler + 4-Wheeler"])
        else:
            vahan_status = random.choice(["No Vehicle", "2-Wheeler Only"])
        
        # GST status (correlated with CIBIL and EPFO)
        if cibil_score > 720 and epfo_status != "Not Registered":
            gst_status = random.choice(["Registered - Regular", "Registered - Composition"])
        elif cibil_score > 650:
            gst_status = random.choice(["Not Registered", "Registered - Composition"])
        else:
            gst_status = "Not Registered"
        
        # Location (Rural/Urban only)
        location = random.choice(["Urban", "Urban", "Urban", "Rural"])  # 75% Urban
        
        # Generate sales guidance based on lead profile
        how_to_communicate = []
        recommended_policies = []
        success_milestone = []
        
        # How to Communicate based on profile
        if cibil_score > 750:
            how_to_communicate.append("Emphasize premium payment flexibility and premium waiver benefits")
            how_to_communicate.append("Highlight claim settlement ratio and service quality")
        elif cibil_score > 650:
            how_to_communicate.append("Focus on affordable term plans with adequate coverage")
            how_to_communicate.append("Explain importance of income protection for family")
        else:
            how_to_communicate.append("Start with basic term insurance education")
            how_to_communicate.append("Address financial concerns with flexible premium options")
        
        if epfo_status != "Not Registered":
            how_to_communicate.append("Leverage EPFO registration as financial awareness indicator")
        else:
            how_to_communicate.append("Educate on EPFO benefits and retirement planning")
        
        if gst_status != "Not Registered":
            how_to_communicate.append("Discuss business continuity insurance needs")
        
        # Recommended Policies based on profile
        if age < 35:
            recommended_policies.append("Term Insurance - 15-20x annual income coverage")
            recommended_policies.append("Critical Illness Rider for early protection")
        elif age < 45:
            recommended_policies.append("Term Insurance - 10-15x annual income coverage")
            recommended_policies.append("Health Insurance for family")
            if epfo_status != "Not Registered":
                recommended_policies.append("ULIP for wealth creation + protection")
        else:
            recommended_policies.append("Term Insurance - 8-10x annual income coverage")
            recommended_policies.append("Pension Plan for retirement security")
            recommended_policies.append("Health Insurance with senior citizen benefits")
        
        if vahan_status != "No Vehicle":
            recommended_policies.append("Personal Accident Cover")
        
        # Success Milestone
        if cibil_score > 750:
            success_milestone.append("Close within 2-3 calls - high conversion potential")
        elif cibil_score > 650:
            success_milestone.append("Close within 3-4 calls with follow-up")
        else:
            success_milestone.append("Nurture for 1-2 weeks before closing attempt")
        
        success_milestone.append("Complete medical documentation within 5 days")
        success_milestone.append("Achieve premium payment commitment on first call")
        
        lead = {
            "id": f"LD{i+1:04d}",
            "phone": masked_phone,
            "name": f"{random.choice(first_names)} {random.choice(last_names)}",
            "age": age,
            "epfo_status": epfo_status,
            "cibil_score": cibil_score,
            "vahan_status": vahan_status,
            "gst_status": gst_status,
            "location": location,
            "score": 0,  # Will be calculated
            "category": "",  # Will be calculated
            "how_to_communicate": how_to_communicate,
            "recommended_policies": recommended_policies,
            "success_milestone": success_milestone
        }
        
        # Calculate lead score
        lead["score"] = calculate_lead_score(lead)
        lead["category"] = categorize_lead(lead["score"])
        
        leads.append(lead)
    
    return leads

def calculate_lead_score(lead: dict) -> int:
    """Calculate lead score based on parameters (0-100)."""
    score = 0
    
    # CIBIL score contribution (40 points)
    cibil = lead["cibil_score"]
    if cibil >= 750:
        score += 40
    elif cibil >= 700:
        score += 35
    elif cibil >= 650:
        score += 25
    elif cibil >= 600:
        score += 15
    else:
        score += 5
    
    # EPFO status contribution (25 points)
    epfo = lead["epfo_status"]
    if "High Balance" in epfo or "Near Retirement" in epfo:
        score += 25
    elif "Medium Balance" in epfo:
        score += 20
    elif "Low Balance" in epfo:
        score += 10
    else:
        score += 0
    
    # GST status contribution (20 points)
    gst = lead["gst_status"]
    if "Regular" in gst:
        score += 20
    elif "Composition" in gst:
        score += 15
    else:
        score += 5
    
    # Vahan status contribution (10 points)
    vahan = lead["vahan_status"]
    if "Multiple" in vahan or "4-Wheeler" in vahan:
        score += 10
    elif "2-Wheeler" in vahan:
        score += 5
    else:
        score += 0
    
    # Age factor (5 points) - middle age preferred
    age = lead["age"]
    if 30 <= age <= 50:
        score += 5
    elif 25 <= age < 30 or 50 < age <= 55:
        score += 3
    else:
        score += 1
    
    return min(100, score)

def categorize_lead(score: int) -> str:
    """Categorize lead based on score."""
    if score >= 70:
        return "High"
    elif score >= 50:
        return "Mid"
    else:
        return "Low"

def load_leads() -> list:
    """Load leads from disk or generate new ones."""
    if os.path.exists(LEADS_FILE):
        try:
            with open(LEADS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    # Generate new leads if file doesn't exist
    leads = generate_lead_profiles(25)
    save_leads(leads)
    return leads

def save_leads(leads: list):
    """Save leads to disk."""
    with open(LEADS_FILE, "w", encoding="utf-8") as f:
        json.dump(leads, f, ensure_ascii=False, indent=2)

def load_lead_allocation() -> dict:
    """Load lead allocation (admin-selected leads)."""
    if os.path.exists(LEAD_ALLOCATION_FILE):
        try:
            with open(LEAD_ALLOCATION_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"allocated_leads": [], "timestamp": None}

def save_lead_allocation(allocation: dict):
    """Save lead allocation to disk."""
    with open(LEAD_ALLOCATION_FILE, "w", encoding="utf-8") as f:
        json.dump(allocation, f, ensure_ascii=False, indent=2)

# Four primary content channels
CONTENT_CHANNELS = ["Canara", "HSBC", "Agency", "DD"]

# Predefined departments (auto-inherited from PDF metadata)
DEPARTMENTS = ["IPRU", "Canara HSBC", "Agency", "Direct Digital"]

def load_channel_videos() -> dict:
    """Load channel-based video structure from disk.
    Returns: { channel: { department: { category: [videos] } } }
    """
    if os.path.exists(CHANNEL_VIDEOS_FILE):
        try:
            with open(CHANNEL_VIDEOS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    # Initialize empty structure for all channels
    return {channel: {} for channel in CONTENT_CHANNELS}

def save_channel_videos(data: dict):
    """Persist channel-based video structure to disk."""
    with open(CHANNEL_VIDEOS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def add_video_to_channel(video: dict, channels: list, department: str, category: str, source_pdf: str):
    """Add a video to specified channels with department/category hierarchy.
    
    Args:
        video: Video metadata dict with id, topic, video_url, etc.
        channels: List of channel names to assign (e.g., ["Canara", "HSBC"])
        department: Department name (e.g., "IPRU")
        category: Category/Topic (e.g., "Term Insurance")
        source_pdf: Source PDF filename
    """
    data = load_channel_videos()
    
    # Enrich video metadata
    video_with_meta = {
        **video,
        "department": department,
        "category": category,
        "source_pdf": source_pdf,
        "channels": channels,
        "assigned_at": time.time(),
        "visible": True
    }
    
    for channel in channels:
        if channel not in data:
            data[channel] = {}
        
        if department not in data[channel]:
            data[channel][department] = {}
        
        if category not in data[channel][department]:
            data[channel][department][category] = []
        
        # Check if video already exists, update if so
        existing = [v for v in data[channel][department][category] if v.get("id") == video.get("id")]
        if existing:
            # Update existing video
            idx = data[channel][department][category].index(existing[0])
            data[channel][department][category][idx] = video_with_meta
        else:
            # Add new video
            data[channel][department][category].append(video_with_meta)
    
    save_channel_videos(data)
    return video_with_meta

def get_videos_by_channel(channel: str) -> dict:
    """Get all videos for a specific channel organized by department -> category."""
    data = load_channel_videos()
    return data.get(channel, {})

def get_all_videos_with_channels() -> list:
    """Get all videos with their channel assignments for admin panel."""
    data = load_channel_videos()
    videos = []
    seen_ids = set()
    
    for channel, departments in data.items():
        for dept, categories in departments.items():
            for category, cat_videos in categories.items():
                for video in cat_videos:
                    vid_id = video.get("id")
                    if vid_id not in seen_ids:
                        seen_ids.add(vid_id)
                        videos.append(video)
    
    return videos

def update_video_channels(video_id: str, new_channels: list):
    """Update channel assignments for a video."""
    data = load_channel_videos()
    
    # Find video in current structure
    video_data = None
    old_channels = []
    for channel, departments in data.items():
        for dept, categories in departments.items():
            for category, cat_videos in categories.items():
                for video in cat_videos:
                    if video.get("id") == video_id:
                        video_data = video
                        old_channels.append(channel)
                        # Remove from old channel if not in new channels
                        if channel not in new_channels:
                            cat_videos.remove(video)
    
    if not video_data:
        return None
    
    # Update video channels
    video_data["channels"] = new_channels
    video_data["updated_at"] = time.time()
    
    # Add to new channels
    dept = video_data.get("department", "General")
    cat = video_data.get("category", "General")
    
    for channel in new_channels:
        if channel not in data:
            data[channel] = {}
        if dept not in data[channel]:
            data[channel][dept] = {}
        if cat not in data[channel][dept]:
            data[channel][dept][cat] = []
        
        # Check if already exists
        existing = [v for v in data[channel][dept][cat] if v.get("id") == video_id]
        if not existing:
            data[channel][dept][cat].append(video_data)
    
    save_channel_videos(data)
    return video_data

def set_video_visibility(video_id: str, visible: bool):
    """Set visibility flag for a video across all channels."""
    data = load_channel_videos()
    
    for channel, departments in data.items():
        for dept, categories in departments.items():
            for category, cat_videos in categories.items():
                for video in cat_videos:
                    if video.get("id") == video_id:
                        video["visible"] = visible
                        video["updated_at"] = time.time()
    
    save_channel_videos(data)
    return True

# Predefined product categories — must match the UI category list
PRODUCT_CATEGORIES = [
    "Term Insurance",
    "Investment Plan",
    "Health Insurance",
    "ULIP",
    "Endowment Plan",
    "Retirement Plan",
    "Child Plan",
    "Group Insurance",
]

def load_uploaded_files() -> list:
    """Load previously uploaded file metadata from disk."""
    if os.path.exists(UPLOADS_FILE):
        try:
            with open(UPLOADS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return []

def save_uploaded_files(files: list):
    """Persist current uploaded file metadata to disk."""
    with open(UPLOADS_FILE, "w", encoding="utf-8") as f:
        json.dump(files, f, ensure_ascii=False, indent=2)

def load_study_material() -> dict:
    """Load study material organised by category from disk.
    Returns a dict: { category_name: [ {video metadata}, … ] }
    """
    if os.path.exists(STUDY_MATERIAL_FILE):
        try:
            with open(STUDY_MATERIAL_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def save_study_material(data: dict):
    """Persist category→videos mapping to disk."""
    with open(STUDY_MATERIAL_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def add_videos_to_category(category: str, videos: list):
    """Append generated video records to the given category in study_material.json."""
    data = load_study_material()
    if category not in data:
        data[category] = []
    data[category].extend(videos)
    save_study_material(data)

app = FastAPI(title="CCMS — Call Center Monitoring System")

# ──────────────────────────────────────────────
# Global state for simplicity
# ──────────────────────────────────────────────
sessions: dict = {}
uploaded_files: list = load_uploaded_files()  # Persisted across restarts

# Track current admin session and content availability for salesperson
current_admin_session_id: str = None  # set when an admin logs in
admin_content_ready: bool = False     # set True when admin logs out after uploading

# ──────────────────────────────────────────────
# Serve Static Files
# ──────────────────────────────────────────────
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/", response_class=HTMLResponse)
async def root():
    html_path = os.path.join(os.path.dirname(__file__), "static", "index-2.html")
    with open(html_path, "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())


# ──────────────────────────────────────────────
# Request / Response Models
# ──────────────────────────────────────────────
class LoginRequest(BaseModel):
    name: str
    employee_id: str
    role: str = "salesperson"  # "admin" or "salesperson"


class AnswersRequest(BaseModel):
    session_id: str
    answers: List[str]  # indexed by question order


class SingleAnswerRequest(BaseModel):
    session_id: str
    question: str
    topic: str
    answer: str


class ReplacementRequest(BaseModel):
    session_id: str
    topic: str



class ReassessmentRequest(BaseModel):
    session_id: str
    question_scores: List[dict]  # [{id, score, topic, feedback}, …]


class ScenarioResponseRequest(BaseModel):
    session_id: str
    response: str


# ──────────────────────────────────────────────
# Helper
# ──────────────────────────────────────────────
def get_session(session_id: str) -> dict:
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found. Please login first.")
    return sessions[session_id]

def ensure_extracted_topics(sess):
    """Ensures that topics are extracted from the document text or existing prompts."""
    # Priority: existing topics > learn_video_prompts > dynamic extraction
    if sess.get("uploaded_doc_topics"):
        return sess["uploaded_doc_topics"]

    extracted_text = (
        sess.get("uploaded_doc_text") or
        sess.get("learn_extracted_text") or
        sess.get("training_content") or ""
    )
    if not extracted_text.strip():
        # Fallback if somehow no text (e.g., direct settings access before upload)
        return []

    topics = []
    topic_contents = {}
    
    # 1. Try AI extraction first (faster than waiting for videos)
    try:
        import agents
        # Limit text for prompt efficiency
        entities = agents.gemini_extract_entities(extracted_text[:12000])
        for e in entities:
            if e.get("heading") and e.get("content"):
                topics.append(e["heading"])
                topic_contents[e["heading"]] = e["content"]
    except Exception as e:
        print(f"Content-based topic extraction failed: {e}")

    # 2. Try getting from video prompts if AI extraction failed or returned nothing
    if not topics and sess.get("learn_video_prompts"):
        for vp in sess["learn_video_prompts"]:
            if vp.get("topic") and vp.get("content"):
                topics.append(vp["topic"])
                topic_contents[vp["topic"]] = vp["content"]

    # 3. Final structural fallback
    if not topics:
        topics = ["General Overview", "Key Policies", "Product Features", "Customer Handling"]
        chunk = max(1, len(extracted_text) // 4)
        for i, t in enumerate(topics):
            topic_contents[t] = extracted_text[i*chunk:(i+1)*chunk]

    topics = topics[:6]
    sess["uploaded_doc_topics"] = topics
    sess["uploaded_doc_topic_contents"] = topic_contents
    return topics


def ensure_topic_pools(sess, topics, extracted_text=None):
    """Ensure topic pools are loaded from memory, disk, or generated on the fly for the given topics."""
    import time, json
    
    qb_dir = os.path.join(os.path.dirname(__file__), "question_bank")
    os.makedirs(qb_dir, exist_ok=True)
    
    import agents

    TARGET_QUESTIONS_PER_TOPIC = 10
    cached_pools = sess.get("topic_pools_cache", {})
    topic_pools = {}

    if not extracted_text:
        import upload
        extracted_text = (
            sess.get("uploaded_doc_text") or
            sess.get("learn_extracted_text") or
            sess.get("training_content") or
            upload.merge_extracted_texts([f for f in globals().get("uploaded_files", [])])
        )

    topic_contents = sess.get("uploaded_doc_topic_contents", {})

    for t in topics:
        safe_name = t.replace(' ', '_').replace('/', '_').replace('&', 'and')[:35]
        filepath = os.path.join(qb_dir, f"{safe_name}.json")
        t_content = topic_contents.get(t, extracted_text)

        if t in cached_pools and len(cached_pools[t]) >= TARGET_QUESTIONS_PER_TOPIC:
            topic_pools[t] = cached_pools[t]
        elif os.path.exists(filepath):
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    existing_qs = json.load(f)
            except Exception:
                existing_qs = []
            
            if len(existing_qs) >= TARGET_QUESTIONS_PER_TOPIC:
                topic_pools[t] = existing_qs
                cached_pools[t] = existing_qs
            else:
                time.sleep(1)  # wait before calling Groq (reduced for speed)
                qs = agents.a2_generate_topic_bank(t, t_content, target_count=TARGET_QUESTIONS_PER_TOPIC)
                with open(filepath, 'w', encoding='utf-8') as f:
                    json.dump(qs, f, ensure_ascii=False, indent=2)
                topic_pools[t] = qs
                cached_pools[t] = qs
        else:
            time.sleep(1)  # wait before calling Groq (reduced for speed)
            qs = agents.a2_generate_topic_bank(t, t_content, target_count=TARGET_QUESTIONS_PER_TOPIC)
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(qs, f, ensure_ascii=False, indent=2)
            topic_pools[t] = qs
            cached_pools[t] = qs

    sess["topic_pools_cache"] = cached_pools
    return topic_pools


# ──────────────────────────────────────────────
# ADMIN SESSION RESET
# ──────────────────────────────────────────────
def admin_session_reset():
    """Clear ALL previous admin data: uploaded files, videos, question bank, sessions."""
    global uploaded_files, admin_content_ready, current_admin_session_id
    # 1. Clear uploaded files list in memory (admin view)
    uploaded_files = []
    # 2. We do NOT wipe the global question_bank folder here anymore, 
    # to allow persistent reuse as requested by the user.
    # 3. Clear generated videos from static/videos/
    vid_dir = os.path.join(os.path.dirname(__file__), "static", "videos")
    if os.path.exists(vid_dir):
        for f in glob.glob(os.path.join(vid_dir, "*")):
            try:
                os.remove(f)
            except Exception:
                pass
    # 4. Clear all sessions
    sessions.clear()
    # 5. Reset flags
    admin_content_ready = False
    current_admin_session_id = None
    # 6. Clear uploaded_files.json
    uf_path = os.path.join(os.path.dirname(__file__), "uploaded_files.json")
    if os.path.exists(uf_path):
        with open(uf_path, "w", encoding="utf-8") as f:
            json.dump([], f)
    # 7. Clear study_material.json (category-video store)
    if os.path.exists(STUDY_MATERIAL_FILE):
        with open(STUDY_MATERIAL_FILE, "w", encoding="utf-8") as f:
            json.dump({}, f)
    print("[Admin Reset] All previous data cleared. System ready for new admin.")


# ──────────────────────────────────────────────
# FILE UPLOAD (TRAINING MATERIALS) — Admin Only
# ──────────────────────────────────────────────

@app.post("/api/upload")
async def api_upload(files: List[UploadFile] = File(...), session_id: str = Form(None)):
    """Upload training files. Admin-only endpoint."""
    # Guard: only admin can upload
    if session_id and session_id in sessions:
        if sessions[session_id].get("role") != "admin":
            raise HTTPException(status_code=403, detail="Only Admin can upload training materials.")
    global uploaded_files
    results = []
    for file in files:
        file_bytes = await file.read()
        res = upload.extract_content(file.filename, file_bytes)
        results.append(res)
        uploaded_files.append(res)
    save_uploaded_files(uploaded_files)  # Persist to disk
    return {"message": f"Successfully processed {len(results)} files.", "files": results}


@app.delete("/api/uploads")
async def clear_uploads():
    """Clear all uploaded training materials (admin action)."""
    global uploaded_files
    uploaded_files = []
    save_uploaded_files(uploaded_files)
    return {"message": "All training materials cleared."}


@app.get("/api/uploads")
async def get_uploads():
    return {"files": uploaded_files}


@app.get("/api/admin/pool")
async def get_admin_pool(session_id: str):
    """Retrieve the full pool of generated questions for manual selection. Admin-only."""
    sess = get_session(session_id)
    if sess.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Only Admin can access the question pool.")
    
    # Ensure topics exist
    topics = ensure_extracted_topics(sess)
    
    # Ensure pools exist natively or from disk/AI
    ensure_topic_pools(sess, topics)
    
    return {
        "pool": sess.get("topic_pools_cache", {}),
        "topics": topics,
        "validity": sess.get("paper_validity", 7)
    }


@app.post("/api/admin/set-paper")
async def set_admin_paper(payload: dict):
    """Save the admin's manual or AI paper selection."""
    session_id = payload.get("session_id")
    mode = payload.get("mode")  # "AI", "Manual", "Custom"
    validity = payload.get("validity", 7)
    sess = get_session(session_id)

    if sess.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Only Admin can set the question paper.")

    sess["paper_validity"] = validity
    sess["paper_mode"] = mode

    if mode in ("Manual", "Custom"):
        # payload['questions'] is a list of full question objects
        selected_qs = payload.get("questions", [])
        if not selected_qs:
            raise HTTPException(status_code=400, detail="Paper must have at least 1 question.")
        if mode == "Manual" and len(selected_qs) != 10:
            raise HTTPException(status_code=400, detail="Manual Pick paper must have exactly 10 questions.")
        sess["quiz_questions"] = selected_qs
        print(f"[Admin] {mode} paper set for session {session_id} ({len(selected_qs)} questions).")
    
    elif mode == "AI":
        # Force a fresh AI generation in the next quiz/generate call
        sess["quiz_questions"] = None
        # Proactively ensure topics are extracted
        ensure_extracted_topics(sess)
        print(f"[Admin] AI Auto-Set triggered for session {session_id}.")

    sess["paper_set"] = True
    return {"message": "Question paper settings updated successfully."}


# ──────────────────────────────────────────────
# PHASE 1 LEARN — Upload + Extract + Videos
# ──────────────────────────────────────────────

@app.post("/api/phase1/learn-upload")
async def phase1_learn_upload(
    files: List[UploadFile] = File(...),
    session_id: str = Form(None),
    category: str = Form("General"),
    department: str = Form("IPRU")
):
    """Upload a file, extract text, store in session and reset question bank state. Admin-only.
    
    Args:
        files: PDF/PPT files to upload
        session_id: Admin session ID
        category: Product category (e.g., Term Insurance)
        department: Department (e.g., IPRU, Canara HSBC) - auto-inherited for video mapping
    """
    # Guard: only admin can upload
    if session_id and session_id in sessions:
        if sessions[session_id].get("role") != "admin":
            raise HTTPException(status_code=403, detail="Only Admin can upload training materials.")
    global uploaded_files
    results = []
    source_filename = "unknown.pdf"
    for file in files:
        file_bytes = await file.read()
        res = upload.extract_content(file.filename, file_bytes)
        res["category"] = category  # attach category metadata to every uploaded file record
        res["department"] = department  # attach department metadata
        results.append(res)
        uploaded_files.append(res)
        source_filename = file.filename
    save_uploaded_files(uploaded_files)
    merged = upload.merge_extracted_texts(results)

    # ── Session-level reset: wipe old question bank & quiz state ──
    if session_id and session_id in sessions:
        sess = sessions[session_id]
        # Store extracted doc text and mark file as uploaded
        sess["file_uploaded"] = True
        sess["uploaded_doc_text"] = merged
        # Full reset of quiz-related state so old questions are never reused
        sess["quiz_questions"] = None
        sess["paper_set"] = False
        sess["wrong_topics"] = []
        sess["used_question_ids"] = {}
        sess["topic_pools_cache"] = {}
        sess["remedial_video_prompts"] = None
        sess["remedial_videos"] = []
        sess["reassessment_questions"] = None
        sess["reassessment_scorecard"] = {}
        sess["uploaded_doc_topics"] = []
        sess["learn_extracted_text"] = merged
        sess["current_upload_category"] = category  # track which category this upload belongs to
        sess["current_upload_department"] = department  # track department for channel mapping
        sess["current_upload_filename"] = source_filename  # track source PDF for reference
        # Also wipe persisted question bank files from disk to force fresh generation
        qb_dir = os.path.join(os.path.dirname(__file__), "question_bank")
        if os.path.exists(qb_dir):
            shutil.rmtree(qb_dir)
        os.makedirs(qb_dir, exist_ok=True)
        print(f"[Upload] Session {session_id}: question bank wiped, ready for fresh generation.")

    return {
        "message": f"Processed {len(results)} file(s).",
        "files": results,
        "extracted_text": merged,
        "char_count": len(merged),
        "category": category,
        "department": department,
        "source_pdf": source_filename,
    }


@app.post("/api/phase1/learn-video-prompts")
def phase1_learn_video_prompts(payload: dict):
    """Generate video prompts from extracted text (stored in payload)."""
    session_id = payload.get("session_id")
    extracted_text = payload.get("extracted_text", "")
    sess = get_session(session_id)
    if not extracted_text:
        raise HTTPException(status_code=400, detail="No extracted text provided.")
    
    try:
        entities = agents.gemini_extract_entities(extracted_text)
        if not entities:
            # Fallback
            entities = [{"heading": "General Overview", "content": extracted_text[:2000]}]
            
        prompts = agents.generate_video_prompts_from_entities(entities)
        
        try:
            training_content = agents.a1_generate_training(sess["name"], sess["employee_id"], extracted_text)
        except Exception as groq_err:
            print(f"Warning: A1 training generation failed ({groq_err}), using extracted text as fallback.")
            training_content = extracted_text
            
        sess["training_content"] = training_content
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Video prompt generation error: {e}")
        
    sess["learn_extracted_text"] = extracted_text
    sess["learn_video_prompts"] = prompts
    return {"prompts": prompts, "training_content": training_content}


@app.post("/api/phase1/learn-generate-videos")
def phase1_learn_generate_videos(payload: dict):
    """Render videos locally for the learn phase using moviepy + gTTS."""
    session_id = payload.get("session_id")
    sess = get_session(session_id)
    prompts = sess.get("learn_video_prompts") or sess.get("video_prompts")
    if not prompts:
        raise HTTPException(status_code=400, detail="Video prompts not generated yet.")

    # Retrieve the category chosen during upload (fallback to "General")
    category = sess.get("current_upload_category", "General")
    # Auto-detect department from category mapping or default to "IPRU"
    department = sess.get("current_upload_department", "IPRU")
    # Get source PDF info
    source_pdf = sess.get("current_upload_filename", "unknown.pdf")
    # Default channels (can be customized by admin later)
    default_channels = payload.get("channels", ["Canara", "HSBC", "Agency", "DD"])

    videos = []
    for p in prompts:
        prompt_id = p.get("id", len(videos) + 1)
        title = p.get("topic", f"Topic {prompt_id}")
        body = p.get("voice_text") or p.get("video_prompt", "")
        try:
            video_url = video_generator.generate_video(title=title, body=body, video_type="learn")
        except Exception as exc:
            print(f"[local-video] Learn video {prompt_id} error: {exc}")
            raise HTTPException(status_code=500, detail=f"Topic {prompt_id} video rendering failed: {str(exc)}")
        videos.append({"id": prompt_id, "prompt": p.get("video_prompt", ""), "video_url": video_url, "topic": title, "category": category})
    sess["learn_videos"] = videos

    # ── Persist videos under their category in study_material.json ──
    add_videos_to_category(category, videos)

    # ── Add videos to channel-based structure with metadata ──
    for video in videos:
        add_video_to_channel(
            video=video,
            channels=default_channels,
            department=department,
            category=category,
            source_pdf=source_pdf
        )

    return {"videos": videos, "category": category, "department": department, "channels": default_channels}


# ──────────────────────────────────────────────
# PHASE 2 — QUIZ SYSTEM
# ──────────────────────────────────────────────

@app.get("/api/phase2/quiz/check-file")
def phase2_check_file(session_id: str):
    """Check if the session has uploaded document content ready for quiz generation.
    Accepts content from any source: new upload flow, video-prompts flow, or legacy training.
    """
    if session_id not in sessions:
        return {"file_uploaded": False, "message": "Session not found."}
    sess = sessions[session_id]
    # Accept ANY of these text sources as proof a document was uploaded
    has_text = bool(
        sess.get("uploaded_doc_text") or
        sess.get("learn_extracted_text") or
        sess.get("training_content")
    )
    # Also auto-sync the flag so future checks are fast
    if has_text and not sess.get("file_uploaded"):
        sess["file_uploaded"] = True
        # Ensure uploaded_doc_text is populated from whichever source has content
        if not sess.get("uploaded_doc_text"):
            sess["uploaded_doc_text"] = (
                sess.get("learn_extracted_text") or
                sess.get("training_content") or ""
            )
    return {"file_uploaded": has_text}


@app.post("/api/phase2/quiz/generate")
def phase2_quiz_generate(payload: dict):
    """Generate question bank (10 questions per topic) from the uploaded document and return a 10-question quiz."""
    import os, random
    TARGET_QUESTIONS_PER_TOPIC = 10  # exactly 10 per topic as required
    QUIZ_SIZE = 10

    session_id = payload.get("session_id")
    sess = get_session(session_id)

    # ── Return existing questions if already set (Manual/Custom) ─────────────
    if sess.get("quiz_questions"):
        print(f"[Phase 2] Returning existing/preset quiz for session {session_id}.")
        return {
            "agent": "A2 (Preset)",
            "questions": sess["quiz_questions"],
            "topics": sess.get("uploaded_doc_topics", []),
            "bank_size": sum(len(v) for v in sess.get("topic_pools_cache", {}).values())
        }

    # ── Resolve document text from any available source ──────────────────────
    # Priority: new upload_doc_text > learn_extracted_text > training_content > global uploads
    extracted_text = (
        sess.get("uploaded_doc_text") or
        sess.get("learn_extracted_text") or
        sess.get("training_content") or
        upload.merge_extracted_texts(uploaded_files)
    )
    if not extracted_text or not extracted_text.strip():
        raise HTTPException(
            status_code=400,
            detail="No document uploaded. Please upload a PDF or PPT in Phase 1 before starting the quiz."
        )
    # Auto-sync session flags so the check-file endpoint stays consistent
    if not sess.get("uploaded_doc_text"):
        sess["uploaded_doc_text"] = extracted_text
    if not sess.get("file_uploaded"):
        sess["file_uploaded"] = True

    # ── Extract/Ensure topics ────────────────────────────────────────────────
    topics = ensure_extracted_topics(sess)
    topic_contents = sess.get("uploaded_doc_topic_contents", {})

    topic_pools = ensure_topic_pools(sess, topics, extracted_text)

    # ── Build initial 10-question quiz (5 MCQ + 5 Theory) ──────────────────────
    mcqs = []
    theories = []
    used_ids: dict = {t: set() for t in topics}

    # Helper to get questions of a specific type
    def get_typed_questions(q_type):
        pool = []
        for t in topics:
            for q in topic_pools.get(t, []):
                if q.get("type") == q_type and q["id"] not in used_ids[t]:
                    pool.append({**q, "topic": t})
        return pool

    # Pick 5 MCQs
    all_available_mcqs = get_typed_questions("mcq")
    if len(all_available_mcqs) >= 5:
        mcqs = random.sample(all_available_mcqs, 5)
    else:
        mcqs = all_available_mcqs
    for q in mcqs:
        used_ids[q["topic"]].add(q["id"])

    # Pick 5 Theory
    all_available_theory = get_typed_questions("theory")
    if len(all_available_theory) >= 5:
        theories = random.sample(all_available_theory, 5)
    else:
        theories = all_available_theory
    for q in theories:
        used_ids[q["topic"]].add(q["id"])

    # Combine (5 MCQs then 5 Theory)
    initial_quiz = mcqs + theories
    for i, q in enumerate(initial_quiz):
        q["q_number"] = i + 1

    sess["quiz_questions"] = initial_quiz
    sess["used_question_ids"] = {t: list(ids) for t, ids in used_ids.items()}
    sess["topic_safe_names"] = {
        t: t.replace(' ', '_').replace('/', '_').replace('&', 'and')[:35] for t in topics
    }

    return {
        "agent": "A2",
        "questions": initial_quiz,
        "topic_count": len(topics),
        "bank_size": sum(len(v) for v in topic_pools.values()),
        "topics": topics
    }


@app.post("/api/phase2/quiz/score-single")
def phase2_quiz_score_single(req: SingleAnswerRequest):
    sess = get_session(req.session_id)
    training_content = sess.get("learn_extracted_text") or sess.get("training_content") or ""
    qa_pairs = [{"id": 1, "question": req.question, "topic": req.topic, "answer": req.answer}]
    try:
        scorecard = agents.a2_score_assessment(qa_pairs, training_content)
        s = scorecard.get("scores", [])[0] if scorecard.get("scores") else {}
        score_val = int(s.get("score", 20))
        passed = score_val >= 15
        
        # Track wrong topics for the remedial phase eventually
        if not passed:
            wrong_topics = sess.get("wrong_topics", [])
            if req.topic not in wrong_topics:
                wrong_topics.append(req.topic)
            sess["wrong_topics"] = wrong_topics
            
        return {"passed": passed, "score": score_val, "feedback": s.get("feedback", "")}
    except Exception as e:
        return {"passed": False, "score": 0, "feedback": f"Error: {e}"}


@app.post("/api/phase2/quiz/get-replacement")
def phase2_quiz_get_replacement(req: ReplacementRequest):
    import os, random
    sess = get_session(req.session_id)
    used_ids = sess.get("used_question_ids", {})
    topic_used = set(used_ids.get(req.topic, []))

    # First try in-memory cache
    cached = sess.get("topic_pools_cache", {}).get(req.topic, [])
    if cached:
        available = [q for q in cached if q["id"] not in topic_used]
        if available:
            new_q = random.choice(available)
            topic_used.add(new_q["id"])
            used_ids[req.topic] = list(topic_used)
            sess["used_question_ids"] = used_ids
            return new_q

    # Fallback: read from disk
    safe = req.topic.replace(' ', '_').replace('/', '_').replace('&', 'and')[:35]
    filepath = os.path.join("question_bank", f"{safe}.txt")
    if os.path.exists(filepath):
        qs = []
        with open(filepath, 'r', encoding='utf-8') as f:
            for idx, line in enumerate(f):
                if line.strip().startswith("Q"):
                    q_text = line.split(". ", 1)[1].strip() if ". " in line else line.strip()
                    qs.append({"id": idx + 1, "question": q_text, "topic": req.topic})
        available = [q for q in qs if q["id"] not in topic_used]
        if available:
            new_q = random.choice(available)
            topic_used.add(new_q["id"])
            used_ids[req.topic] = list(topic_used)
            sess["used_question_ids"] = used_ids
            return new_q

    return {"exhausted": True, "topic": req.topic}


@app.post("/api/phase2/quiz/remedial-prompts")
async def phase2_quiz_remedial_prompts(payload: dict):
    """Generate 2-3 remedial video prompts per failed topic from the uploaded document."""
    session_id = payload.get("session_id")
    sess = get_session(session_id)
    wrong_topics = sess.get("wrong_topics", [])
    if not wrong_topics:
        return {"prompts": [], "message": "No wrong topics — all questions passed!"}
    # Use the session's uploaded doc as knowledge source
    doc_text = sess.get("uploaded_doc_text") or sess.get("learn_extracted_text") or ""
    try:
        prompts = agents.a1_generate_remedial_video_prompts(wrong_topics, doc_text=doc_text, videos_per_topic=2)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Remedial prompt error: {e}")
    sess["remedial_video_prompts"] = prompts
    return {"agent": "A1", "prompts": prompts, "wrong_topics": wrong_topics}


@app.post("/api/phase2/quiz/generate-remedial")
async def phase2_quiz_generate_remedial(payload: dict):
    """Render 2-3 remedial videos per failed topic using local video generator."""
    session_id = payload.get("session_id")
    sess = get_session(session_id)
    prompts = sess.get("remedial_video_prompts", [])
    if not prompts:
        return {"videos": [], "message": "No remedial prompts to render."}

    # Remedial videos belong to the same category as the original uploaded document
    category = sess.get("current_upload_category", "General")

    videos = []
    for p in prompts:
        prompt_id = p.get("id", len(videos) + 1)
        topic = p.get("topic", f"Topic {prompt_id}")
        body = p.get("voice_text") or p.get("video_prompt", "")
        try:
            video_url = video_generator.generate_video(title=f"📚 Review: {topic}", body=body, video_type="remedial")
        except Exception as exc:
            print(f"[local-video] Remedial video {prompt_id} error: {exc}")
            raise HTTPException(status_code=500, detail=f"Remedial video {prompt_id} rendering failed: {str(exc)}")
        videos.append({"id": prompt_id, "topic": topic, "prompt": p.get("video_prompt", ""), "video_url": video_url, "category": category})
    sess["remedial_videos"] = videos

    # ── Persist remedial videos under their category in study_material.json ──
    add_videos_to_category(category, videos)

    return {"agent": "A1", "videos": videos}


@app.post("/api/phase2/quiz/reassessment")
async def phase2_quiz_reassessment(payload: dict):
    """Generate exactly 10 new questions targeting ONLY the failed/weak topics from uploaded doc."""
    session_id = payload.get("session_id")
    sess = get_session(session_id)
    wrong_topics = sess.get("wrong_topics", [])
    # Only use text from the session's uploaded document
    training_content = sess.get("uploaded_doc_text") or sess.get("learn_extracted_text") or sess.get("training_content") or ""

    if not training_content:
        raise HTTPException(status_code=400, detail="No uploaded document found. Complete Phase 1 first.")

    # If no wrong topics, use all quiz topics (shouldn't normally happen in re-assessment flow)
    if not wrong_topics:
        quiz_qs = sess.get("quiz_questions") or []
        wrong_topics = list(dict.fromkeys(
            q.get("topic", "") for q in quiz_qs if q.get("topic")
        ))
        if not wrong_topics:
            wrong_topics = sess.get("uploaded_doc_topics") or ["General Overview"]

    # Collect questions already used so we never repeat them
    used_questions = set()
    for q in (sess.get("quiz_questions") or []):
        used_questions.add(q.get("question", "").strip().lower())
    for q in (sess.get("reassessment_questions") or []):
        used_questions.add(q.get("question", "").strip().lower())

    try:
        raw = agents.a2_generate_reassessment(
            training_content,
            wrong_topics,
            num_questions=10,
            used_questions=list(used_questions)
        )
    except Exception as e:
        print(f"Reassessment generation AI error: {e}. Using fallback.")
        raw = "[]"

    import re
    questions = []
    try:
        match = re.search(r'\[.*\]', raw, re.DOTALL)
        if match:
            questions = json.loads(match.group())
    except Exception:
        pass

    # Ensure consistent typing and exactly 10 questions (5 MCQ, 5 Theory)
    mcqs = []
    theories = []
    if isinstance(questions, list):
        mcqs = [q for q in questions if isinstance(q, dict) and q.get("type") == "mcq" and "options" in q][:5]
        theories = [q for q in questions if isinstance(q, dict) and q.get("type") == "theory"][:5]

    # Fill gaps if AI failed to give a balanced mix
    while len(mcqs) < 5:
        idx = len(mcqs) + 1
        t = wrong_topics[idx % len(wrong_topics)]
        mcqs.append({
            "id": idx,
            "type": "mcq",
            "question": f"Which of the following is a key requirement for {t}?",
            "options": {"A": "Standard Procedure", "B": "Optional Step", "C": "Third-party audit", "D": "None of the above"},
            "answer": "A",
            "topic": t
        })
    
    while len(theories) < 5:
        idx = len(theories) + 6
        t = wrong_topics[idx % len(wrong_topics)]
        theories.append({
            "id": idx,
            "type": "theory",
            "question": f"Describe the step-by-step process for handling {t} according to the documents.",
            "topic": t
        })

    final_questions = mcqs + theories
    for i, q in enumerate(final_questions):
        q["id"] = i + 1

    sess["reassessment_questions"] = final_questions
    return {"agent": "A2", "questions": final_questions, "wrong_topics": wrong_topics}


@app.post("/api/phase2/quiz/score-reassessment")
async def phase2_quiz_score_reassessment(req: AnswersRequest):
    """Score the reassessment answers."""
    sess = get_session(req.session_id)
    questions = sess.get("reassessment_questions")
    if not questions:
        raise HTTPException(status_code=400, detail="Reassessment questions not generated.")
    training_content = sess.get("learn_extracted_text") or sess.get("training_content") or ""
    qa_pairs = [
        {"id": q["id"], "question": q["question"], "answer": req.answers[i] if i < len(req.answers) else ""}
        for i, q in enumerate(questions)
    ]
    try:
        scorecard = agents.a2_score_assessment(qa_pairs, training_content)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Reassessment scoring error: {e}")
    sess["reassessment_scorecard"] = scorecard
    return {"agent": "A2", "scorecard": scorecard}


# ──────────────────────────────────────────────
# NEW BULK-SUBMIT ENDPOINTS (Adaptive Assessment Loop)
# ──────────────────────────────────────────────
PASS_SCORE_PER_Q  = 15   # Each question scored out of 20; ≥15 = passed
PASS_THRESHOLD_PCT = 60  # Overall % needed to advance to Phase 3


@app.post("/api/phase2/quiz/submit-all")
async def phase2_quiz_submit_all(payload: dict):
    """
    Submit all 10 initial quiz answers at once.
    Returns a full topic-wise report: scores, topic breakdown, pass/fail, weak topics.
    Stores the attempt in assessment_reports history.
    """
    session_id = payload.get("session_id")
    answers    = payload.get("answers", [])
    sess       = get_session(session_id)
    questions  = sess.get("quiz_questions", [])

    if not questions:
        raise HTTPException(status_code=400, detail="No quiz questions. Please generate quiz first.")

    training_content = (
        sess.get("uploaded_doc_text") or
        sess.get("learn_extracted_text") or
        sess.get("training_content") or ""
    )

    mcq_pairs = []
    theory_pairs = []
    for i, q in enumerate(questions):
        ans = answers[i] if i < len(answers) else ""
        pair = {
            "id": q["id"],
            "question": q["question"],
            "topic": q.get("topic", "General"),
            "answer": ans,
            "type": q.get("type", "theory")
        }
        if q.get("type") == "mcq":
            mcq_pairs.append(pair)
        else:
            theory_pairs.append(pair)

    # 1. Score Theory via AI
    scorecard = {"scores": [], "total_score": 0, "percentage": 0, "weak_skills": [], "scorecard_summary": ""}
    if theory_pairs:
        try:
            scorecard = agents.a2_score_assessment_with_topics(theory_pairs, training_content)
        except Exception as e:
            print(f"Theory scoring error: {e}")
            scorecard = {"scores": [{"id": p["id"], "topic": p["topic"], "score": 0, "feedback": f"Scoring error: {e}"} for p in theory_pairs]}

    # 2. Score MCQs locally
    mcq_scores = []
    for pair in mcq_pairs:
        q_data = next((q for q in questions if q["id"] == pair["id"]), {})
        correct_ans = q_data.get("answer", "A")
        is_correct = pair["answer"].strip().upper() == correct_ans.strip().upper()
        score_val = 20 if is_correct else 0
        
        fb = f"✅ Correct Answer: {correct_ans}\n\n"
        if is_correct:
            fb += "Excellent! You selected the right option."
        else:
            fb += f"❌ Incorrect. You selected '{pair['answer']}', but the correct one was '{correct_ans}'."
        
        mcq_scores.append({
            "id": pair["id"],
            "topic": pair["topic"],
            "score": score_val,
            "passed": is_correct,
            "feedback": fb
        })

    # 3. Merge
    theory_results = scorecard.get("scores", [])
    if not isinstance(theory_results, list):
        theory_results = []
        
    all_scores: list = theory_results + mcq_scores
    all_scores.sort(key=lambda x: x["id"])
    scorecard["scores"] = all_scores
    
    total       = sum(int(s.get("score", 0)) for s in all_scores)
    max_total   = len(questions) * 20
    percentage  = round((total / max_total) * 100) if max_total > 0 else 0
    scorecard["total_score"] = total
    scorecard["percentage"]  = percentage

    wrong_topics  = []
    correct_ids   = []
    incorrect_ids = []
    for s in all_scores:
        sc_val = int(s.get("score", 0))
        s["passed"] = sc_val >= PASS_SCORE_PER_Q
        if s["passed"]:
            correct_ids.append(s["id"])
        else:
            incorrect_ids.append(s["id"])
            topic = s.get("topic", "")
            if topic and topic not in wrong_topics:
                wrong_topics.append(topic)

    passed = percentage >= PASS_THRESHOLD_PCT

    # Persist to session
    sess["quiz_scorecard"] = scorecard
    sess["wrong_topics"]   = wrong_topics
    sess["quiz_answers"]   = answers

    # Track independent per-attempt report
    attempt_num = len(sess.get("assessment_reports", [])) + 1
    sess.setdefault("assessment_reports", []).append({
        "attempt":      attempt_num,
        "type":         "initial",
        "scorecard":    scorecard,
        "wrong_topics": wrong_topics,
        "passed":       passed,
        "percentage":   percentage,
        "correct_ids":  correct_ids,
        "incorrect_ids": incorrect_ids,
    })

    return {
        "agent":         "A2",
        "scorecard":     scorecard,
        "passed":        passed,
        "wrong_topics":  wrong_topics,
        "percentage":    percentage,
        "pass_threshold": PASS_THRESHOLD_PCT,
        "correct_ids":   correct_ids,
        "incorrect_ids": incorrect_ids,
        "attempt":       attempt_num,
    }


@app.post("/api/phase2/quiz/submit-reassessment-all")
async def phase2_quiz_submit_reassessment_all(payload: dict):
    """
    Submit all re-assessment answers at once.
    Evaluates with same criteria, updates wrong_topics for the next potential round,
    and appends an independent report to assessment_reports history.
    Supports infinite re-assessment loops until the employee passes.
    """
    session_id = payload.get("session_id")
    answers    = payload.get("answers", [])
    sess       = get_session(session_id)
    questions  = sess.get("reassessment_questions", [])

    if not questions:
        raise HTTPException(status_code=400, detail="No re-assessment questions found.")

    training_content = (
        sess.get("uploaded_doc_text") or
        sess.get("learn_extracted_text") or
        sess.get("training_content") or ""
    )
    
    mcq_pairs = []
    theory_pairs = []
    for i, q in enumerate(questions):
        ans = answers[i] if i < len(answers) else ""
        pair = {
            "id": q["id"],
            "question": q["question"],
            "topic": q.get("topic", "General"),
            "answer": ans,
            "type": q.get("type", "theory")
        }
        if q.get("type") == "mcq":
            mcq_pairs.append(pair)
        else:
            theory_pairs.append(pair)

    # 1. Score Theory via AI
    scorecard = {"scores": [], "total_score": 0, "percentage": 0, "weak_skills": [], "scorecard_summary": ""}
    if theory_pairs:
        try:
            scorecard = agents.a2_score_assessment_with_topics(theory_pairs, training_content)
        except Exception as e:
            print(f"Re-assessment theory scoring error: {e}")
            scorecard = {"scores": [{"id": p["id"], "topic": p["topic"], "score": 0, "feedback": f"Scoring error: {e}"} for p in theory_pairs]}

    # 2. Score MCQs locally
    mcq_scores = []
    for pair in mcq_pairs:
        # Re-assess questions are usually generated on the fly, so they should have 'answer' key
        correct_ans = pair.get("answer", "A") # Fallback if missing
        is_correct = pair["answer"].strip().upper() == correct_ans.strip().upper()
        score_val = 20 if is_correct else 0
        
        fb = f"✅ Correct Answer: {correct_ans}\n\n"
        if is_correct:
            fb += "Excellent! You got it right this time."
        else:
            fb += f"❌ Incorrect. You selected '{pair['answer']}', but the correct one was '{correct_ans}'."
        
        mcq_scores.append({
            "id": pair["id"],
            "topic": pair["topic"],
            "score": score_val,
            "passed": is_correct,
            "feedback": fb
        })

    # 3. Merge
    theory_results = scorecard.get("scores", [])
    if not isinstance(theory_results, list):
        theory_results = []
    all_scores: list = theory_results + mcq_scores
    all_scores.sort(key=lambda x: x["id"])
    scorecard["scores"] = all_scores

    total      = sum(int(s.get("score", 0)) for s in all_scores)
    max_total  = len(questions) * 20
    percentage = round((total / max_total) * 100) if max_total > 0 else 0
    scorecard["total_score"] = total
    scorecard["percentage"]  = percentage

    new_wrong_topics = []
    correct_ids      = []
    incorrect_ids    = []
    for s in all_scores:
        sc_val = int(s.get("score", 0))
        s["passed"] = sc_val >= PASS_SCORE_PER_Q
        if s["passed"]:
            correct_ids.append(s["id"])
        else:
            incorrect_ids.append(s["id"])
            topic = s.get("topic", "")
            if topic and topic not in new_wrong_topics:
                new_wrong_topics.append(topic)

    passed = percentage >= PASS_THRESHOLD_PCT

    # Update wrong topics so next re-assessment targets only the still-failing areas
    sess["reassessment_scorecard"] = scorecard
    sess["wrong_topics"]           = new_wrong_topics

    attempt_num = len(sess.get("assessment_reports", [])) + 1
    sess.setdefault("assessment_reports", []).append({
        "attempt":       attempt_num,
        "type":          "reassessment",
        "scorecard":     scorecard,
        "wrong_topics":  new_wrong_topics,
        "passed":        passed,
        "percentage":    percentage,
        "correct_ids":   correct_ids,
        "incorrect_ids": incorrect_ids,
    })

    return {
        "agent":          "A2",
        "scorecard":      scorecard,
        "passed":         passed,
        "wrong_topics":   new_wrong_topics,
        "percentage":     percentage,
        "pass_threshold": PASS_THRESHOLD_PCT,
        "correct_ids":    correct_ids,
        "incorrect_ids":  incorrect_ids,
        "attempt":        attempt_num,
    }


@app.post("/api/login")
async def login(req: LoginRequest):
    global current_admin_session_id, admin_content_ready
    role = req.role.lower().strip() if req.role else "salesperson"
    session_id = f"{req.employee_id}_{req.name.replace(' ', '_')}"

    # ── Admin login: full system reset ──
    if role == "admin":
        admin_session_reset()
        current_admin_session_id = session_id
        admin_content_ready = False
        print(f"[Login] Admin '{req.name}' logged in. System reset complete.")

    # ── Salesperson login: just create session, borrow admin content ──
    if role == "salesperson":
        print(f"[Login] Salesperson '{req.name}' logged in.")

    sessions[session_id] = {
        "name": req.name,
        "employee_id": req.employee_id,
        "role": role,
        "phase": 1,
        "attempt": 1,
        # File upload tracking
        "file_uploaded": False,          # True once a file is uploaded this session
        "uploaded_doc_text": None,        # Text extracted from the uploaded document
        "uploaded_doc_topics": [],        # Topics extracted from the document
        # Phase 1 — Learn
        "training_content": None,
        "assessment_questions": None,
        "scorecard": {},
        "p1_supervisor": {},
        # Learn upload (new 3-phase flow)
        "learn_extracted_text": None,
        "learn_filename": None,
        "learn_video_prompts": None,
        "learn_videos": [],
        # Phase 2 — Quiz (new 3-phase flow)
        "paper_set": False,
        "quiz_questions": None,
        "quiz_answers": [],
        "quiz_scorecard": {},
        "wrong_topics": [],
        "used_question_ids": {},
        "topic_pools_cache": {},          # In-memory cache of question pools by topic
        "remedial_video_prompts": None,
        "remedial_videos": [],
        "reassessment_questions": None,
        "reassessment_scorecard": {},
        # Re-assessment data (old flow, kept for compatibility)
        "reassessment_questions_old": None,
        "scorecard_reassessment": {},
        # Video Learning Generator data
        "video_prompts": None,
        "videos": [],
        # Phase 2 (old) — Live Calls
        "scenario": None,
        "current_lead_id": None,
        "call_response": None,
        "call_feedback": None,
        "kpi_data": {},
        "improvements": None,
        "p2_supervisor": {},
        # Per-lead history
        "lead_history": {},
    }

    # ── If salesperson, auto-load admin content into session ──
    if role == "salesperson" and current_admin_session_id and current_admin_session_id in sessions:
        admin_sess = sessions[current_admin_session_id]
        if admin_sess.get("learn_videos") or admin_sess.get("uploaded_doc_text"):
            sess = sessions[session_id]
            sess["learn_videos"] = admin_sess.get("learn_videos", [])
            sess["learn_extracted_text"] = admin_sess.get("learn_extracted_text")
            sess["uploaded_doc_text"] = admin_sess.get("uploaded_doc_text")
            sess["uploaded_doc_topics"] = admin_sess.get("uploaded_doc_topics", [])
            sess["training_content"] = admin_sess.get("training_content")
            sess["learn_video_prompts"] = admin_sess.get("learn_video_prompts")
            sess["file_uploaded"] = True
            sess["paper_set"] = admin_sess.get("paper_set", False)
            sess["quiz_questions"] = admin_sess.get("quiz_questions")
            sess["remedial_videos"] = admin_sess.get("remedial_videos", [])
            print(f"[Login] Salesperson '{req.name}' loaded admin content (paper_set={sess['paper_set']}).")

    return {
        "session_id": session_id, 
        "name": req.name, 
        "employee_id": req.employee_id, 
        "role": role,
        "paper_set": sessions[session_id].get("paper_set", False),
        "file_uploaded": sessions[session_id].get("file_uploaded", False) or (sessions[session_id].get("learn_extracted_text") is not None)
    }


@app.post("/api/admin/logout")
async def admin_logout(payload: dict):
    """Admin logs out — marks content as ready for salesperson consumption."""
    global admin_content_ready
    session_id = payload.get("session_id")
    if session_id and session_id in sessions:
        sess = sessions[session_id]
        if sess.get("role") != "admin":
            raise HTTPException(status_code=403, detail="Only admin can use this endpoint.")
        admin_content_ready = True
        print(f"[Admin Logout] Admin '{sess.get('name')}' logged out. Content ready for salesperson.")
    return {"message": "Admin logged out. Content is now available for salesperson."}


@app.get("/api/admin/content-status")
async def admin_content_status():
    """Check if admin has uploaded content that salesperson can consume."""
    has_content = bool(uploaded_files) or admin_content_ready
    admin_name = None
    if current_admin_session_id and current_admin_session_id in sessions:
        admin_name = sessions[current_admin_session_id].get("name")
    return {
        "content_available": has_content,
        "admin_name": admin_name,
        "num_files": len(uploaded_files),
    }


# ──────────────────────────────────────────────
# CHANNEL-BASED VIDEO DISTRIBUTION - Admin APIs
# ──────────────────────────────────────────────

@app.get("/api/admin/channels/videos")
async def admin_get_all_videos_with_channels(session_id: str):
    """Get all videos with their channel assignments, departments, and categories.
    Admin-only endpoint for managing video distribution.
    """
    if session_id not in sessions or sessions[session_id].get("role") != "admin":
        raise HTTPException(status_code=403, detail="Only Admin can access video channel management.")
    
    videos = get_all_videos_with_channels()
    return {
        "videos": videos,
        "channels": CONTENT_CHANNELS,
        "departments": DEPARTMENTS
    }


@app.get("/api/channels/{channel}/videos")
async def get_channel_videos(channel: str):
    """Get all videos for a specific channel organized by department -> category.
    Public endpoint for users to browse videos by channel.
    """
    if channel not in CONTENT_CHANNELS:
        raise HTTPException(status_code=400, detail=f"Invalid channel. Must be one of: {', '.join(CONTENT_CHANNELS)}")
    
    videos = get_videos_by_channel(channel)
    return {
        "channel": channel,
        "structure": videos
    }


@app.post("/api/admin/channels/update")
async def admin_update_video_channels(payload: dict):
    """Update channel assignments for a video.
    Admin-only endpoint to assign/reassign videos to channels.
    """
    session_id = payload.get("session_id")
    if session_id not in sessions or sessions[session_id].get("role") != "admin":
        raise HTTPException(status_code=403, detail="Only Admin can update video channels.")
    
    video_id = payload.get("video_id")
    new_channels = payload.get("channels", [])
    
    if not video_id:
        raise HTTPException(status_code=400, detail="video_id is required.")
    
    # Validate channels
    invalid_channels = [c for c in new_channels if c not in CONTENT_CHANNELS]
    if invalid_channels:
        raise HTTPException(status_code=400, detail=f"Invalid channels: {', '.join(invalid_channels)}")
    
    updated_video = update_video_channels(video_id, new_channels)
    if not updated_video:
        raise HTTPException(status_code=404, detail="Video not found.")
    
    return {
        "message": "Video channel assignments updated successfully.",
        "video": updated_video
    }


@app.post("/api/admin/channels/visibility")
async def admin_set_video_visibility(payload: dict):
    """Set visibility flag for a video (show/hide from users).
    Admin-only endpoint to manage video visibility.
    """
    session_id = payload.get("session_id")
    if session_id not in sessions or sessions[session_id].get("role") != "admin":
        raise HTTPException(status_code=403, detail="Only Admin can update video visibility.")
    
    video_id = payload.get("video_id")
    visible = payload.get("visible", True)
    
    if not video_id:
        raise HTTPException(status_code=400, detail="video_id is required.")
    
    result = set_video_visibility(video_id, visible)
    if not result:
        raise HTTPException(status_code=404, detail="Video not found.")
    
    return {
        "message": f"Video visibility set to {visible}.",
        "video_id": video_id,
        "visible": visible
    }


@app.get("/api/channels/list")
async def get_channels_list():
    """Get list of available content channels."""
    return {
        "channels": CONTENT_CHANNELS,
        "departments": DEPARTMENTS
    }


# ──────────────────────────────────────────────
# LEAD MANAGEMENT - Admin & Salesperson APIs
# ──────────────────────────────────────────────

@app.get("/api/admin/leads")
async def admin_get_all_leads(session_id: str):
    """Get all leads with scores and categories for admin panel.
    Admin-only endpoint for lead allocation.
    """
    if session_id not in sessions or sessions[session_id].get("role") != "admin":
        raise HTTPException(status_code=403, detail="Only Admin can access lead management.")
    
    leads = load_leads()
    allocation = load_lead_allocation()
    
    # Mark which leads are currently allocated
    allocated_ids = set(allocation.get("allocated_leads", []))
    for lead in leads:
        lead["allocated"] = lead["id"] in allocated_ids
    
    return {
        "leads": leads,
        "allocation": allocation,
        "categories": {"High": 0, "Mid": 0, "Low": 0}
    }


@app.post("/api/admin/leads/allocate")
async def admin_allocate_leads(payload: dict):
    """Allocate selected leads for salesperson practice.
    Admin-only endpoint.
    """
    session_id = payload.get("session_id")
    if session_id not in sessions or sessions[session_id].get("role") != "admin":
        raise HTTPException(status_code=403, detail="Only Admin can allocate leads.")
    
    selected_lead_ids = payload.get("lead_ids", [])
    
    if not selected_lead_ids:
        raise HTTPException(status_code=400, detail="At least one lead must be selected.")
    
    # Calculate category distribution for reference
    leads = load_leads()
    selected_leads = [l for l in leads if l["id"] in selected_lead_ids]
    
    category_counts = {"High": 0, "Mid": 0, "Low": 0}
    for lead in selected_leads:
        category_counts[lead["category"]] = category_counts.get(lead["category"], 0) + 1
    
    # Save allocation
    allocation = {
        "allocated_leads": selected_lead_ids,
        "timestamp": time.time(),
        "category_counts": category_counts
    }
    save_lead_allocation(allocation)
    
    return {
        "message": f"Successfully allocated {len(selected_lead_ids)} leads for practice.",
        "allocation": allocation
    }


@app.get("/api/salesperson/leads")
async def salesperson_get_allocated_leads(session_id: str):
    """Get leads allocated by admin for salesperson practice.
    Returns only admin-selected leads in tabular format.
    """
    if session_id not in sessions or sessions[session_id].get("role") != "salesperson":
        raise HTTPException(status_code=403, detail="Only Salesperson can access allocated leads.")
    
    allocation = load_lead_allocation()
    allocated_ids = allocation.get("allocated_leads", [])
    
    if not allocated_ids:
        return {
            "leads": [],
            "message": "No leads allocated by admin yet."
        }
    
    all_leads = load_leads()
    allocated_leads = [l for l in all_leads if l["id"] in allocated_ids]
    
    return {
        "leads": allocated_leads,
        "total": len(allocated_leads)
    }


@app.post("/api/admin/leads/regenerate")
async def admin_regenerate_leads(payload: dict):
    """Regenerate all lead profiles with new random data.
    Admin-only endpoint for fresh lead generation.
    """
    session_id = payload.get("session_id")
    if session_id not in sessions or sessions[session_id].get("role") != "admin":
        raise HTTPException(status_code=403, detail="Only Admin can regenerate leads.")
    
    count = payload.get("count", 25)
    new_leads = generate_lead_profiles(count)
    save_leads(new_leads)
    
    # Clear existing allocation when leads are regenerated
    save_lead_allocation({"allocated_leads": [], "timestamp": None})
    
    return {
        "message": f"Successfully regenerated {len(new_leads)} lead profiles.",
        "leads": new_leads
    }


@app.post("/api/phase1/training")
async def phase1_training(payload: dict):
    session_id = payload.get("session_id")
    sess = get_session(session_id)
    try:
        extracted_content = upload.merge_extracted_texts(uploaded_files)
        output = agents.a1_generate_training(sess["name"], sess["employee_id"], extracted_content)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"A1 Training Agent error: {str(e)}")
    sess["training_content"] = output
    return {"agent": "A1", "role": "Training Director", "output": output, "num_files_used": len(uploaded_files)}


@app.post("/api/phase1/video-prompts")
async def phase1_video_prompts(payload: dict):
    """A1 generates 3 video scene-description prompts from the training content."""
    session_id = payload.get("session_id")
    sess = get_session(session_id)
    if not sess["training_content"]:
        raise HTTPException(status_code=400, detail="Training must be completed first.")
    try:
        prompts = agents.a1_generate_video_prompts(sess["training_content"])
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"A1 Video Prompt Agent error: {str(e)}")
    sess["video_prompts"] = prompts
    return {"agent": "A1", "role": "Training Director", "prompts": prompts}


@app.post("/api/phase1/generate-videos")
async def phase1_generate_videos(payload: dict):
    """Generate training videos locally using moviepy + gTTS."""
    session_id = payload.get("session_id")
    sess = get_session(session_id)
    prompts = sess.get("video_prompts")
    if not prompts:
        raise HTTPException(status_code=400, detail="Video prompts not generated yet. Call /video-prompts first.")

    videos = []
    for p in prompts:
        prompt_id = p.get("id", len(videos) + 1)
        title = p.get("topic", f"CCMS Training | Topic {prompt_id}")
        body = p.get("voice_text") or p.get("video_prompt", "")
        try:
            video_url = video_generator.generate_video(title=title, body=body, video_type="learn")
        except Exception as exc:
            print(f"[local-video] Video {prompt_id} error: {exc}")
            raise HTTPException(status_code=500, detail=f"Topic {prompt_id} video rendering failed: {str(exc)}")
        videos.append({"id": prompt_id, "prompt": p.get("video_prompt", ""), "video_url": video_url})

    sess["videos"] = videos
    return {"agent": "A1", "role": "Training Director", "videos": videos}


@app.post("/api/phase1/assessment")
async def phase1_assessment(payload: dict):
    session_id = payload.get("session_id")
    sess = get_session(session_id)
    if not sess["training_content"]:
        raise HTTPException(status_code=400, detail="Training must be completed first.")
    try:
        raw = agents.a2_generate_assessment(sess["training_content"])
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"A2 Assessment Agent error: {str(e)}")

    # Parse JSON questions
    import re
    questions = []
    try:
        match = re.search(r'\[.*\]', raw, re.DOTALL)
        if match:
            questions = json.loads(match.group())
    except Exception:
        # Fallback: wrap raw text as single item
        questions = [{"id": i + 1, "question": f"Question {i + 1} (parse error)"} for i in range(5)]

    sess["assessment_questions"] = questions
    return {"agent": "A2", "role": "Assessment Simulator", "questions": questions}


@app.post("/api/phase1/score")
async def phase1_score(req: AnswersRequest):
    sess = get_session(req.session_id)
    if not sess["assessment_questions"]:
        raise HTTPException(status_code=400, detail="Assessment questions not generated.")

    questions = sess["assessment_questions"]
    qa_pairs = []
    for i, q in enumerate(questions):
        qa_pairs.append({
            "id": q["id"],
            "question": q["question"],
            "answer": req.answers[i] if i < len(req.answers) else ""
        })

    try:
        scorecard = agents.a2_score_assessment(qa_pairs, sess["training_content"])
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"A2 Scoring Agent error: {str(e)}")
    sess["scorecard"] = scorecard
    sess["attempt"] += 1
    return {"agent": "A2", "role": "Assessment Simulator", "scorecard": scorecard}


@app.post("/api/phase1/reassessment")
async def phase1_reassessment(req: ReassessmentRequest):
    """
    Generates 5 new targeted questions based on which specific questions scored < 15.
    Called by the frontend after the initial scoring reveals partial failures.
    """
    sess = get_session(req.session_id)
    if not sess["training_content"]:
        raise HTTPException(status_code=400, detail="Training content not found. Complete training first.")

    # Identify failed questions (threshold = 15 / 20)
    failed = [qs for qs in req.question_scores if int(qs.get("score", 20)) < 15]
    if not failed:
        raise HTTPException(status_code=400, detail="No failed questions detected — all scores are ≥ 15.")

    # Build a de-duplicated list of failed topic strings for the LLM
    failed_topics = list(dict.fromkeys(
        qs.get("topic") or qs.get("feedback") or f"Question {qs.get('id', '?')}"
        for qs in failed
    ))

    try:
        raw = agents.a2_generate_reassessment(sess["training_content"], failed_topics)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"A2 Re-Assessment Agent error: {str(e)}")

    # Parse JSON questions (same pattern as /phase1/assessment)
    import re as _re
    questions = []
    try:
        match = _re.search(r'\[.*\]', raw, _re.DOTALL)
        if match:
            questions = json.loads(match.group())
    except Exception:
        questions = [{"id": i + 1, "question": f"Re-Assessment Question {i + 1} (parse error)"} for i in range(5)]

    sess["reassessment_questions"] = questions
    return {
        "agent": "A2",
        "role": "Assessment Simulator",
        "questions": questions,
        "failed_topics": failed_topics,
    }


@app.post("/api/phase1/score-reassessment")
async def phase1_score_reassessment(req: AnswersRequest):
    """
    Scores the employee's answers to the re-assessment questions.
    Reuses the same A2 scoring function; stores result separately so
    the original scorecard is preserved for the A0 supervisor.
    """
    sess = get_session(req.session_id)
    questions = sess.get("reassessment_questions")
    if not questions:
        raise HTTPException(status_code=400, detail="Re-assessment questions not generated yet.")

    qa_pairs = []
    for i, q in enumerate(questions):
        qa_pairs.append({
            "id": q["id"],
            "question": q["question"],
            "answer": req.answers[i] if i < len(req.answers) else ""
        })

    try:
        scorecard = agents.a2_score_assessment(qa_pairs, sess["training_content"])
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"A2 Re-Assessment Scoring error: {str(e)}")

    sess["scorecard_reassessment"] = scorecard
    return {"agent": "A2", "role": "Assessment Simulator", "scorecard": scorecard}


@app.post("/api/phase1/supervisor")
async def phase1_supervisor(payload: dict):
    session_id = payload.get("session_id")
    sess = get_session(session_id)

    # ── Deterministic health check — no LLM ──────────────────────────────────
    # The LLM cannot reliably distinguish "PDF quality issues" from agent failures.
    # We compute the report purely from real session data instead.
    training_content = sess.get("training_content") or ""
    scorecard = sess.get("scorecard") or {}

    a1_ok = len(training_content.strip()) > 100
    a2_ok = "percentage" in scorecard  # scorecard was filled by A2

    a1_status = "healthy" if a1_ok else "issue"
    a2_status = "healthy" if a2_ok else "issue"
    overall_ok = a1_ok and a2_ok
    pct = scorecard.get("percentage", 0)

    # Run LLM supervisor only for its narrative log (never for status/action)
    supervisor_log = ""
    try:
        llm_health = agents.a0_phase1_health_check(
            sess["name"], training_content, scorecard
        )
        supervisor_log = llm_health.get("supervisor_log", "")
    except Exception:
        supervisor_log = "Supervisor review complete."

    health = {
        "a1_status": a1_status,
        "a2_status": a2_status,
        "a1_notes": "Training module successfully generated and delivered." if a1_ok
                    else "A1 produced no training content — please retry.",
        "a2_notes": f"Assessment completed. Score: {pct}%",
        "overall_health": "healthy" if overall_ok else "issue",
        "action": "Continue Flow" if overall_ok else "Log Issue \u00b7 Alert Manager",
        "supervisor_log": supervisor_log or f"Phase 1 complete. A1: {a1_status}. A2: {a2_status}. Score: {pct}%.",
    }
    # ──────────────────────────────────────────────────────────────────────────

    sess["p1_supervisor"] = health
    return {"agent": "A0", "role": "Supervisor", "health_report": health}



# ──────────────────────────────────────────────
# PAGE 2 — LIVE CALLS & PERFORMANCE
# ──────────────────────────────────────────────

# Static lead catalogue — used by the frontend to show the lead picker
LEAD_CATALOGUE = [
    {"id": 1, "name": "Aakash Sharma", "type": "Business Owner", "badge": "Business"},
    {"id": 2, "name": "Priya Iyer",     "type": "IT Director, MNC", "badge": "Salaried"},
    {"id": 3, "name": "Rohan Mehta",    "type": "Tech Startup CEO", "badge": "Business"},
    {"id": 4, "name": "Sunita Rao",     "type": "Govt Consultant",   "badge": "Salaried"}
]


@app.get("/api/phase2/lead-options")
async def get_lead_options():
    """Return the fixed lead catalogue for the lead picker UI."""
    return {"leads": LEAD_CATALOGUE}


@app.post("/api/phase2/scenario")
async def phase2_scenario(payload: dict):
    session_id = payload.get("session_id")
    lead_id = payload.get("lead_id")  # Optional int
    sess = get_session(session_id)

    try:
        scenario = agents.a3_generate_scenario(sess["name"], lead_id=lead_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"A3 Scenario Agent error: {str(e)}")
    sess["scenario"] = scenario
    sess["current_lead_id"] = lead_id
    sess["phase"] = 2

    # Initialise lead history entry
    if lead_id is not None:
        if lead_id not in sess["lead_history"]:
            sess["lead_history"][lead_id] = {}
        sess["lead_history"][lead_id]["scenario"] = scenario
        sess["lead_history"][lead_id]["status"] = "Active"

    return {"agent": "A3", "role": "Lead Gen / Conversion", "scenario": scenario}


@app.post("/api/phase2/feedback")
async def phase2_feedback(req: ScenarioResponseRequest):
    sess = get_session(req.session_id)
    if not sess["scenario"]:
        raise HTTPException(status_code=400, detail="No scenario found. Generate a scenario first.")

    sess["call_response"] = req.response
    try:
        feedback = agents.a4_analyze_call(sess["scenario"], req.response)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"A4 Feedback Agent error: {str(e)}")
    sess["call_feedback"] = feedback

    # Store per-lead
    lead_id = sess.get("current_lead_id")
    if lead_id is not None and lead_id in sess.get("lead_history", {}):
        sess["lead_history"][lead_id]["response"] = req.response
        sess["lead_history"][lead_id]["feedback"] = feedback

    return {"agent": "A4", "role": "Feedback Call Analyzer", "feedback": feedback}


@app.post("/api/phase2/kpi")
async def phase2_kpi(payload: dict):
    session_id = payload.get("session_id")
    sess = get_session(session_id)

    try:
        kpi = agents.a3_calculate_kpi(
            sess["name"],
            sess["scenario"] or "",
            sess["call_response"] or "",
            sess["call_feedback"] or "",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"A3 KPI Agent error: {str(e)}")
    sess["kpi_data"] = kpi

    # Store per-lead and mark as Finished
    lead_id = sess.get("current_lead_id")
    if lead_id is not None and lead_id in sess.get("lead_history", {}):
        sess["lead_history"][lead_id]["kpi"] = kpi
        sess["lead_history"][lead_id]["status"] = "Finished"
        result = "Successful" if kpi.get("conversion_rate", 0) >= 50 else "Unsuccessful"
        sess["lead_history"][lead_id]["result"] = result

    return {"agent": "A3", "role": "Lead Gen / Conversion", "kpi": kpi}


@app.post("/api/phase2/improvement")
async def phase2_improvement(payload: dict):
    session_id = payload.get("session_id")
    sess = get_session(session_id)

    try:
        suggestions = agents.a5_suggest_improvements(
            sess["name"],
            sess["scorecard"],
            sess["kpi_data"],
            sess["call_feedback"] or "",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"A5 Improvement Agent error: {str(e)}")
    sess["improvements"] = suggestions
    return {"agent": "A5", "role": "Continuous Improvement", "suggestions": suggestions}


@app.post("/api/phase2/supervisor")
async def phase2_supervisor(payload: dict):
    session_id = payload.get("session_id")
    sess = get_session(session_id)

    try:
        health = agents.a0_phase2_health_check(
            sess["name"],
            sess["training_content"] or "",
            sess["scorecard"],
            sess["scenario"] or "",
            sess["call_feedback"] or "",
            sess["improvements"] or "",
            sess["kpi_data"],
        )

        # ── Code-level Guardrails against LLM Hallucinations ──
        # Force healthy status if output exists and is appropriately long
        a1_ok = len((sess.get("training_content") or "").strip()) > 100
        a2_ok = "percentage" in sess.get("scorecard", {})
        a3_ok = len((sess.get("scenario") or "").strip()) > 100
        a4_ok = len((sess.get("call_feedback") or "").strip()) > 100
        a5_ok = len((sess.get("improvements") or "").strip()) > 100
        
        health["a1_status"] = "healthy" if a1_ok else "issue"
        health["a2_status"] = "healthy" if a2_ok else "issue"
        health["a3_status"] = "healthy" if a3_ok else "issue"
        health["a4_status"] = "healthy" if a4_ok else "issue"
        health["a5_status"] = "healthy" if a5_ok else "issue"
        
        all_healthy = all([a1_ok, a2_ok, a3_ok, a4_ok, a5_ok])
        health["overall_health"] = "healthy" if all_healthy else "issue"
        
        # Override panic actions if all agents produced valid outputs
        if all_healthy:
            # We preserve the employee recommendation (Keep/Develop/Drop),
            # but force the action string to avoid the red Alert Manager UI.
            health["action"] = "Continue \u00b7 Keep Employee"
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"A0 Supervisor Agent error: {str(e)}")
    sess["p2_supervisor"] = health
    return {"agent": "A0", "role": "Supervisor", "health_report": health}


# ──────────────────────────────────────────────
# Dashboard data endpoint
# ──────────────────────────────────────────────
@app.get("/api/study-material/categories")
def get_study_material_categories():
    """Return the list of supported product categories for the upload UI."""
    data = load_study_material()
    cats = list(PRODUCT_CATEGORIES)
    for c in data.keys():
        if c not in cats:
            cats.append(c)
    return {"categories": cats}

class CategoryRequest(BaseModel):
    name: str

@app.post("/api/study-material/categories")
def add_study_material_category(req: CategoryRequest):
    data = load_study_material()
    if req.name not in data:
        data[req.name] = []
        save_study_material(data)
    return {"message": "Category added", "category": req.name}



@app.get("/api/study-material")
def get_study_material():
    """Return the study material organised by category.
    Each category entry contains all generated videos stored under it.
    Only categories that actually have videos are returned.
    """
    data = load_study_material()
    # Build a response keeping only non-empty categories, maintaining canonical order
    ordered = {}
    for cat in PRODUCT_CATEGORIES:
        if cat in data and data[cat]:
            ordered[cat] = data[cat]
    # Append any ad-hoc categories not in the predefined list (e.g. "General")
    for cat, vids in data.items():
        if cat not in ordered and vids:
            ordered[cat] = vids
    return {"categories": ordered}


@app.get("/api/dashboard/{session_id}")
async def get_dashboard(session_id: str):
    sess = get_session(session_id)
    
    # Auto-sync videos from admin session if the current user lacks them (e.g., generated post-login)
    if sess.get("role") != "admin":
        admin_sess = next((s for s in sessions.values() if s.get("role") == "admin"), None)
        if admin_sess:
            if admin_sess.get("learn_videos") and not sess.get("learn_videos"):
                sess["learn_videos"] = admin_sess["learn_videos"]
            if admin_sess.get("remedial_videos") and not sess.get("remedial_videos"):
                sess["remedial_videos"] = admin_sess["remedial_videos"]

    sc = sess.get("scorecard", {})
    kpi = sess.get("kpi_data", {})
    p1_sup = sess.get("p1_supervisor", {})
    p2_sup = sess.get("p2_supervisor", {})
    lead_history_raw = sess.get("lead_history", {})

    # Build lead history list for frontend
    lead_history = [
        {
            "lead_id": lid,
            "status": data.get("status", "Active"),
            "result": data.get("result"),
            "kpi": data.get("kpi"),
        }
        for lid, data in lead_history_raw.items()
    ]

    # Compute lead stats
    finished   = [h for h in lead_history if h["status"] == "Finished"]
    unfinished  = [h for h in lead_history if h["status"] != "Finished"]
    successful  = [h for h in finished if h.get("result") == "Successful"]
    unsuccessful = [h for h in finished if h.get("result") == "Unsuccessful"]

    final_rec = p2_sup.get("final_recommendation", "Pending")
    rec_color = {"Keep": "green", "Develop": "yellow", "Drop": "red"}.get(final_rec, "cyan")

    agent_health = {
        "A1": p1_sup.get("a1_status") or p2_sup.get("a1_status") or "pending",
        "A2": p1_sup.get("a2_status") or p2_sup.get("a2_status") or "pending",
        "A3": p2_sup.get("a3_status", "pending"),
        "A4": p2_sup.get("a4_status", "pending"),
        "A5": p2_sup.get("a5_status", "pending"),
    }

    return {
        "employee_name": sess["name"],
        "employee_id": sess["employee_id"],
        "training_score": sc.get("percentage", 0),
        "assessment_score": sc.get("percentage", 0),
        "weak_skills": sc.get("weak_skills", []),
        "scorecard_summary": sc.get("scorecard_summary", ""),
        "call_performance_score": kpi.get("call_quality_score", 0),
        "conversion_rate": kpi.get("conversion_rate", 0),
        "objection_handling_score": kpi.get("objection_handling_score", 0),
        "empathy_score": kpi.get("empathy_score", 0),
        "is_declining": kpi.get("is_declining", False),
        "agent_health": agent_health,
        "p1_supervisor_log": p1_sup.get("supervisor_log", ""),
        "p2_supervisor_log": p2_sup.get("supervisor_log", ""),
        "final_recommendation": final_rec,
        "recommendation_reason": p2_sup.get("recommendation_reason", ""),
        "rec_color": rec_color,
        "phase": sess["phase"],
        # Lead stats
        "leads_finished":    len(finished),
        "leads_unfinished":  len(unfinished),
        "leads_successful":  len(successful),
        "leads_unsuccessful": len(unsuccessful),
        "lead_history": lead_history,
        "learn_videos": sess.get("learn_videos", []),
        "remedial_videos": sess.get("remedial_videos", []),
    }
from fastapi.responses import StreamingResponse

@app.get("/api/download")
async def proxy_download(url: str, filename: str = "download.mp4"):
    import httpx
    
    async def fetch_stream():
        async with httpx.AsyncClient() as client:
            async with client.stream("GET", url) as r:
                if r.status_code != 200:
                    yield b"Error downloading file"
                    return
                async for chunk in r.aiter_bytes():
                    yield chunk
                    
    return StreamingResponse(
        fetch_stream(),
        media_type="video/mp4",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'}
    )

class ChatRequest(BaseModel):
    session_id: str
    query: str

@app.post("/api/chat")
def api_chat(req: ChatRequest):
    sess = get_session(req.session_id)
    context = sess.get("learn_extracted_text", "")
    try:
        reply = agents.chat_with_assistant(req.query, extracted_context=context)
        return {"response": reply}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
import json
import os
import re
from urllib.parse import quote
from dotenv import load_dotenv
import database
import email_service

load_dotenv()

AGENCY_KNOWLEDGE = {
    "company": "AM Developers",
    "phone_primary": "8971987220",
    "phone_secondary": "7821964008",
    "email": "contact@amdevelopers.in",
    "hours": "Mon - Sat: 9:00 AM - 9:00 PM IST (WhatsApp support 7 days a week)",
    "packages": [
        {
            "name": "Starter Package",
            "price": "₹2,999",
            "delivery": "3 - 4 Days",
            "pages": "1 to 3 Custom Pages",
            "support": "30 Days Free Support",
            "best_for": "Local businesses, clinics, personal services, and landing pages",
            "highlights": [
                "Mobile, Tablet & Desktop Responsive",
                "WhatsApp Instant Chat Integration",
                "Contact & Inquiry Lead Form",
                "Google Maps Business Embed",
            ],
        },
        {
            "name": "Growth / Pro Package",
            "price": "₹5,499",
            "delivery": "4 - 5 Days",
            "pages": "Up to 7 Custom Pages",
            "support": "60 Days Priority Support",
            "best_for": "Established businesses seeking consistent leads and strong local SEO",
            "highlights": [
                "Modern Cyan/Purple Neon or Custom Branding",
                "Interactive Quote/Cost Calculator",
                "Local SEO & Google Search Console Setup",
                "Blazing-Fast Speed Optimization",
            ],
        },
        {
            "name": "E-Commerce Store",
            "price": "₹9,999",
            "delivery": "6 - 7 Days",
            "pages": "Full Product Catalog + Cart",
            "support": "90 Days Dedicated Support",
            "best_for": "Bakeries, boutiques, retail shops, and direct-to-consumer brands",
            "highlights": [
                "Unlimited Product Showcase & Shopping Cart",
                "UPI / Razorpay Online Payment Gateway",
                "WhatsApp 1-Click Order Generation",
                "Admin Panel & Discount Coupon Codes",
            ],
        },
        {
            "name": "Custom Web Application",
            "price": "Starting ₹12,999",
            "delivery": "10+ Days",
            "pages": "Custom Modules & Dashboards",
            "support": "Dedicated Founder Support",
            "best_for": "Portals, booking engines, logistics trackers, and SaaS MVPs",
            "highlights": [
                "Python Flask + SQL Server / SQLite Backend",
                "Role-Based Admin & Customer Dashboards",
                "Automated Email / WhatsApp Notifications",
            ],
        },
    ],
    "calculator": {
        "types": {
            "starter": {"name": "Starter Business Website", "price": 2999, "days": 4},
            "pro": {"name": "Professional Business Website", "price": 4999, "days": 5},
            "ecommerce": {"name": "E-Commerce Online Store", "price": 7999, "days": 7},
            "custom": {"name": "Custom Web Application", "price": 12999, "days": 10},
        },
        "pages": {
            "1-3": {"label": "1 to 3 Pages", "price": 0, "days": 0},
            "4-7": {"label": "4 to 7 Pages", "price": 1500, "days": 1},
            "8-15": {"label": "8 to 15 Pages", "price": 3500, "days": 2},
        },
        "addons": {
            "admin": {"label": "Admin CMS Dashboard", "price": 2000, "days": 2},
            "payment": {"label": "UPI & Online Payment Gateway", "price": 1500, "days": 1},
            "seo": {"label": "Advanced SEO & Google My Business", "price": 1200, "days": 1},
        },
    },
}

DEFAULT_QUICK_REPLIES = [
    "💰 Pricing Packages",
    "🧮 Estimate My Website Cost",
    "📁 Show Portfolio",
    "📞 Request Callback",
    "🔍 Track My Inquiry",
]


def get_active_ai_mode():
    """Returns which AI engine is active based on configured environment keys."""
    if os.environ.get("GEMINI_API_KEY", "").strip():
        return "gemini"
    if os.environ.get("OPENAI_API_KEY", "").strip():
        return "openai"
    return "built-in"


def build_whatsapp_url(message_text, phone=None):
    target_phone = phone or AGENCY_KNOWLEDGE["phone_primary"]
    return f"https://wa.me/91{target_phone}?text={quote(message_text)}"


def get_welcome_payload(page_context="/"):
    """Generates an initial greeting tailored to the current page."""
    ctx = (page_context or "/").lower()
    if "pricing" in ctx:
        greeting = (
            "Hi! 👋 I'm the **AM Developers AI Assistant**.\n\n"
            "Comparing our plans? Our **Starter Package** is ₹2,999, **Growth/Pro** is ₹5,499, and **E-Commerce Store** is ₹9,999. "
            "Tell me about your business and I'll recommend the best fit—or calculate an exact quote for you!"
        )
    elif "portfolio" in ctx:
        greeting = (
            "Hi! 👋 Welcome to our **Portfolio**.\n\n"
            "I can walk you through projects like **Star Bakery**, **Evolve Fitness**, or **SwiftDeliver Logistics**, "
            "or tell you what it would cost to build something similar for your business."
        )
    elif "track" in ctx:
        greeting = (
            "Hi! 👋 Looking to check on an existing project inquiry?\n\n"
            "Share your **Inquiry ID** (like `#1`) or your **phone number**, and I'll look up its live status for you right here."
        )
    elif "services" in ctx:
        greeting = (
            "Hi! 👋 I'm the **AM Developers AI Assistant**.\n\n"
            "Ask me about **Business Websites**, **E-Commerce Stores**, **Custom Web Apps**, timelines, or SEO—and I can prepare an instant estimate."
        )
    else:
        greeting = (
            "Hi! 👋 Welcome to **AM Developers**! I'm your AI website assistant.\n\n"
            "I can help you:\n"
            "• Compare **website packages** (starting at ₹2,999)\n"
            "• Calculate a **custom project estimate & timeline**\n"
            "• Explore our **live portfolio** or **track an inquiry**\n"
            "• Book a **free founder callback** in seconds"
        )

    return {
        "reply": greeting,
        "intent": "greeting",
        "engine_mode": get_active_ai_mode(),
        "quick_replies": DEFAULT_QUICK_REPLIES,
        "cards": [],
    }


def _safe_load_state(session_row):
    raw = (session_row or {}).get("state_json") or "{}"
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _extract_phone(text):
    """Extracts a 10+ digit phone number from text if present."""
    digits_matches = re.findall(r"(?:\+?91[\s-]*)?([6-9]\d{9})\b", text or "")
    if digits_matches:
        return digits_matches[0]
    generic = re.findall(r"\b(\d{10,12})\b", text or "")
    return generic[0] if generic else None


def _extract_email(text):
    match = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text or "")
    return match.group(0) if match else None


def _extract_inquiry_id(text):
    """Extracts explicit inquiry reference numbers like '#5', 'ref 5', 'inquiry 5'."""
    patterns = [
        r"#(\d{1,6})\b",
        r"\b(?:inquiry|ref|reference|ticket|id)\s*(?:no\.?|number|#|:)?\s*(\d{1,6})\b",
    ]
    for pat in patterns:
        m = re.search(pat, text or "", re.IGNORECASE)
        if m:
            return int(m.group(1))
    stripped = (text or "").strip()
    if stripped.isdigit() and len(stripped) <= 6:
        return int(stripped)
    return None


def _parse_estimate_from_text(text):
    """Computes an accurate AM Developers quote from natural-language requirements."""
    t = (text or "").lower()
    calc = AGENCY_KNOWLEDGE["calculator"]

    # Determine website type
    if any(k in t for k in ("ecommerce", "e-commerce", "store", "shop", "cart", "sell online", "bakery", "boutique", "product")):
        wtype = calc["types"]["ecommerce"]
        type_key = "ecommerce"
    elif any(k in t for k in ("web app", "webapp", "portal", "dashboard", "saas", "booking", "tracking", "crm", "erp", "custom app")):
        wtype = calc["types"]["custom"]
        type_key = "custom"
    elif any(k in t for k in ("pro", "growth", "corporate", "professional", "company")):
        wtype = calc["types"]["pro"]
        type_key = "pro"
    else:
        wtype = calc["types"]["starter"]
        type_key = "starter"

    # Determine page count tier
    pages_tier = calc["pages"]["1-3"]
    page_num_match = re.search(r"(\d+)\s*(?:page|pages|pg)", t)
    if page_num_match:
        n_pages = int(page_num_match.group(1))
        if n_pages >= 8:
            pages_tier = calc["pages"]["8-15"]
        elif n_pages >= 4:
            pages_tier = calc["pages"]["4-7"]
    elif any(k in t for k in ("8-15", "many pages", "large portal")):
        pages_tier = calc["pages"]["8-15"]
    elif any(k in t for k in ("4-7", "5 pages", "6 pages", "7 pages", "medium")):
        pages_tier = calc["pages"]["4-7"]

    # Upgrade starter to pro automatically if 4+ pages without explicit starter
    if type_key == "starter" and pages_tier["price"] > 0 and "starter" not in t:
        wtype = calc["types"]["pro"]
        type_key = "pro"

    # Detect add-ons
    selected_addons = []
    if any(k in t for k in ("admin", "cms", "panel", "manage content", "update myself")):
        selected_addons.append(calc["addons"]["admin"])
    if any(k in t for k in ("payment", "upi", "razorpay", "phonepe", "gpay", "stripe", "checkout")):
        selected_addons.append(calc["addons"]["payment"])
    if any(k in t for k in ("seo", "google rank", "search console", "google my business", "gmb")):
        selected_addons.append(calc["addons"]["seo"])

    total_price = wtype["price"] + pages_tier["price"] + sum(a["price"] for a in selected_addons)
    total_days = wtype["days"] + pages_tier["days"] + sum(a["days"] for a in selected_addons)

    return {
        "type_key": type_key,
        "type_name": wtype["name"],
        "base_price": wtype["price"],
        "pages_label": pages_tier["label"],
        "pages_price": pages_tier["price"],
        "addons": selected_addons,
        "total_price": total_price,
        "days_range": f"{total_days} - {total_days + 2} Days",
    }


def _handle_inquiry_lookup(text):
    """Safely looks up an inquiry by ID or phone/email and formats a status card."""
    inq_id = _extract_inquiry_id(text)
    phone = _extract_phone(text)
    email = _extract_email(text)

    matches = []
    if inq_id:
        inq = database.get_inquiry(inq_id)
        if inq:
            matches = [inq]
    elif phone or email:
        matches = database.get_inquiries_by_search(phone or email)

    if not matches:
        return {
            "reply": (
                "I couldn't find an inquiry matching that reference yet. "
                "Please double-check your **Inquiry ID** (e.g. `#3`), **phone number**, or **email address**, "
                "or visit the Track Inquiry page directly."
            ),
            "intent": "track_inquiry_not_found",
            "quick_replies": ["🔍 Track #1", "📞 Request Callback", "💰 Pricing Packages"],
            "cards": [
                {
                    "type": "action",
                    "title": "Open Inquiry Tracking Portal",
                    "subtitle": "Search by ID, phone number, or email",
                    "cta_label": "Go to Track Inquiry",
                    "cta_url": "/track-inquiry",
                }
            ],
        }

    inq = matches[0]
    status = inq.get("status", "New")
    msg_count = inq.get("message_count", 0)
    track_url = f"/inquiry/{inq['id']}"
    reply = (
        f"Here is the live status for **Inquiry #{inq['id']}**:\n\n"
        f"• **Client:** {inq.get('name')}\n"
        f"• **Service:** {inq.get('service') or 'Custom Project'}\n"
        f"• **Budget:** {inq.get('budget') or 'Flexible'}\n"
        f"• **Status:** **{status}**\n"
        f"• **Messages in Thread:** {msg_count}"
    )
    if len(matches) > 1:
        reply += f"\n\n*(Found {len(matches)} matching inquiries—showing the most recent one.)*"

    return {
        "reply": reply,
        "intent": "track_inquiry",
        "quick_replies": ["💬 Message Founders on WhatsApp", "🧮 Estimate Another Project", "📁 View Portfolio"],
        "cards": [
            {
                "type": "inquiry_status",
                "id": inq["id"],
                "name": inq.get("name"),
                "service": inq.get("service") or "Custom Project",
                "budget": inq.get("budget") or "Flexible",
                "status": status,
                "message_count": msg_count,
                "cta_label": f"Open Thread #{inq['id']}",
                "cta_url": track_url,
            }
        ],
    }


def create_lead_from_chat(session_row, name, phone, email="", service="Website Consultation", budget="Flexible", message="Requested via AM AI Website Assistant"):
    """Creates an inquiry in dbo.inquiries, links the assistant session, and sends confirmation email if available."""
    inquiry_id = database.add_inquiry(
        name=name.strip(),
        email=(email or "").strip(),
        phone=phone.strip(),
        service=service.strip(),
        budget=budget.strip(),
        message=message.strip(),
        source="AI Website Assistant",
    )
    if session_row:
        database.link_assistant_session_inquiry(
            session_id=session_row["id"],
            inquiry_id=inquiry_id,
            visitor_name=name.strip(),
            visitor_phone=phone.strip(),
            visitor_email=(email or "").strip() or None,
        )

    if email and "@" in email:
        try:
            created = database.get_inquiry(inquiry_id)
            if created:
                base_url = os.environ.get("SITE_URL", "http://127.0.0.1:5000/")
                email_service.send_inquiry_confirmation(created, base_url)
        except Exception as exc:
            print(f"[AI ASSISTANT] Confirmation email skipped: {exc}")

    return inquiry_id


def _handle_lead_capture_turn(session_row, state, user_message):
    """Handles multi-turn callback/lead collection inside chat."""
    lead = state.get("lead_draft", {})
    phone = _extract_phone(user_message)
    email = _extract_email(user_message)

    if phone:
        lead["phone"] = phone
    if email:
        lead["email"] = email

    # Extract name if user wrote "my name is ..." or if we explicitly asked for name
    name_match = re.search(r"(?:my name is|i am|i'm|this is)\s+([A-Za-z][A-Za-z\s]{1,40})", user_message, re.IGNORECASE)
    if name_match:
        candidate = name_match.group(1).strip(" .,!?")
        if not any(w in candidate.lower() for w in ("looking", "interested", "calling", "want", "need")):
            lead["name"] = candidate.title()
    elif state.get("awaiting") == "name" and not phone and not email:
        cleaned = re.sub(r"[^A-Za-z\s.]", "", user_message).strip()
        if 2 <= len(cleaned) <= 45:
            lead["name"] = cleaned.title()

    # Check if user mentioned a service/requirement
    low = user_message.lower()
    if any(k in low for k in ("ecommerce", "e-commerce", "store", "shop")):
        lead["service"] = "E-Commerce Store"
        lead.setdefault("budget", "₹9,999")
    elif any(k in low for k in ("starter", "basic", "2999", "2,999")):
        lead["service"] = "Starter Package"
        lead.setdefault("budget", "₹2,999")
    elif any(k in low for k in ("growth", "pro", "5499", "5,499", "business website")):
        lead["service"] = "Growth / Pro Website"
        lead.setdefault("budget", "₹5,499")
    elif any(k in low for k in ("custom", "web app", "portal", "dashboard")):
        lead["service"] = "Custom Web Application"
        lead.setdefault("budget", "₹12,999+")

    if not lead.get("notes") and len(user_message.strip()) > 6 and state.get("awaiting") not in ("name", "phone"):
        lead["notes"] = user_message.strip()

    # If user wants to cancel lead capture
    if any(k in low for k in ("cancel", "never mind", "nevermind", "skip", "not now")):
        state.pop("awaiting", None)
        state.pop("lead_draft", None)
        database.update_assistant_session_state(session_row["id"], json.dumps(state))
        return {
            "reply": "No problem at all! Let me know anytime if you'd like to explore packages, calculate a quote, or chat on WhatsApp.",
            "intent": "lead_cancelled",
            "quick_replies": DEFAULT_QUICK_REPLIES,
            "cards": [],
        }

    # Check what's still missing
    if not lead.get("name"):
        state["awaiting"] = "name"
        state["lead_draft"] = lead
        database.update_assistant_session_state(session_row["id"], json.dumps(state))
        return {
            "reply": "I'd love to arrange a **free founder callback** for you! 😊\n\nWhat's your **full name**? *(Or you can use the quick form button below.)*",
            "intent": "lead_collect_name",
            "quick_replies": ["Cancel"],
            "cards": [{"type": "lead_form_prompt", "title": "Quick Callback Form", "subtitle": "Fill name & phone in one step"}],
        }

    if not lead.get("phone"):
        state["awaiting"] = "phone"
        state["lead_draft"] = lead
        database.update_assistant_session_state(session_row["id"], json.dumps(state))
        return {
            "reply": f"Thanks, **{lead['name']}**! What's your **10-digit phone or WhatsApp number** so our founders can reach you?",
            "intent": "lead_collect_phone",
            "quick_replies": ["Cancel"],
            "cards": [{"type": "lead_form_prompt", "title": "Quick Callback Form", "subtitle": "Enter phone & optional email"}],
        }

    # Both name & phone collected -> save inquiry!
    service = lead.get("service") or state.get("last_estimate_service") or "Website Consultation"
    budget = lead.get("budget") or state.get("last_estimate_budget") or "Flexible"
    notes = lead.get("notes") or "Callback requested via AM Developers AI Website Assistant."

    inquiry_id = create_lead_from_chat(
        session_row=session_row,
        name=lead["name"],
        phone=lead["phone"],
        email=lead.get("email", ""),
        service=service,
        budget=budget,
        message=notes,
    )

    state.pop("awaiting", None)
    state.pop("lead_draft", None)
    database.update_assistant_session_state(session_row["id"], json.dumps(state))

    track_url = f"/inquiry/{inquiry_id}"
    wa_url = build_whatsapp_url(f"Hi AM Developers! I just submitted Inquiry #{inquiry_id} ({service}) via the AI Assistant.")
    return {
        "reply": (
            f"Awesome, **{lead['name']}**! 🎉 Your inquiry **#{inquiry_id}** has been registered.\n\n"
            f"• **Service:** {service}\n"
            f"• **Estimated Budget:** {budget}\n"
            f"• **Phone:** {lead['phone']}\n\n"
            f"Our founders typically respond within **10 minutes** during business hours. You can track live updates using the link below!"
        ),
        "intent": "lead_created",
        "lead_created": {"inquiry_id": inquiry_id, "track_url": track_url},
        "quick_replies": ["📁 View Portfolio", "🧮 Estimate Another Project", "💬 Chat on WhatsApp"],
        "cards": [
            {
                "type": "inquiry_status",
                "id": inquiry_id,
                "name": lead["name"],
                "service": service,
                "budget": budget,
                "status": "New",
                "message_count": 0,
                "cta_label": f"Track Inquiry #{inquiry_id}",
                "cta_url": track_url,
                "wa_url": wa_url,
            }
        ],
    }


def _built_in_reply(session_row, user_message, page_context="/"):
    """Rule-assisted, data-grounded local conversational engine."""
    text = (user_message or "").strip()
    low = text.lower()
    state = _safe_load_state(session_row)

    # 1. Continue active lead-capture flow if waiting on name/phone
    if state.get("awaiting") in ("name", "phone"):
        return _handle_lead_capture_turn(session_row, state, text)

    # 2. Inquiry tracking intent
    if any(k in low for k in ("track", "status", "check inquiry", "my inquiry", "ticket", "ref #")) or _extract_inquiry_id(text):
        # If user didn't give an ID/phone/email yet, ask for it
        if not (_extract_inquiry_id(text) or _extract_phone(text) or _extract_email(text)):
            return {
                "reply": (
                    "I can check your inquiry status right away! 🔍\n\n"
                    "Please share your **Inquiry ID** (for example `#1` or `#4`) or the **phone number / email** you used when submitting."
                ),
                "intent": "track_inquiry_prompt",
                "quick_replies": ["Track #1", "Track #2", "📞 Request Callback"],
                "cards": [
                    {
                        "type": "action",
                        "title": "Inquiry Tracking Portal",
                        "subtitle": "Or search directly on our tracking page",
                        "cta_label": "Open Track Inquiry",
                        "cta_url": "/track-inquiry",
                    }
                ],
            }
        return _handle_inquiry_lookup(text)

    # 3. Lead / Callback / Start project intent
    if any(k in low for k in ("callback", "call me", "book a call", "get started", "hire", "contact me", "request quote", "talk to founder", "speak to")):
        # If they already included phone & name in one message, process immediately
        return _handle_lead_capture_turn(session_row, state, text)

    # 4. Cost Estimator intent
    if any(k in low for k in ("estimate", "calculator", "how much", "quote for", "cost for", "cost of", "budget for", "pages", "payment gateway", "admin panel", "cms")):
        # If it's a generic "estimate my website cost" prompt without specifics, explain & offer quick options
        if low in ("estimate my website cost", "🧮 estimate my website cost", "estimate", "cost calculator"):
            return {
                "reply": (
                    "Sure! Tell me what you're looking to build—for example:\n"
                    "• *\"5-page business website with SEO\"*\n"
                    "• *\"E-commerce store with UPI payment gateway and admin panel\"*\n"
                    "• *\"Custom web app with 10 pages\"*\n\n"
                    "I'll calculate the exact price and delivery timeline for you!"
                ),
                "intent": "cost_estimator_prompt",
                "quick_replies": [
                    "Estimate 5-page business site with SEO",
                    "Estimate E-commerce store with UPI",
                    "Estimate Custom Web App with Admin CMS",
                ],
                "cards": [
                    {
                        "type": "action",
                        "title": "Interactive Cost Calculator",
                        "subtitle": "Configure website type, pages & add-ons visually",
                        "cta_label": "Open Cost Calculator",
                        "cta_url": "/#calculatorSection",
                    }
                ],
            }

        est = _parse_estimate_from_text(text)
        state["last_estimate_service"] = f"{est['type_name']} ({est['pages_label']})"
        state["last_estimate_budget"] = f"₹{est['total_price']:,}"
        database.update_assistant_session_state(session_row["id"], json.dumps(state))

        addons_text = ", ".join(f"{a['label']} (+₹{a['price']:,})" for a in est["addons"]) if est["addons"] else "WhatsApp Sync & Speed Optimization (Included FREE)"
        wa_msg = (
            f"Hi AM Developers! The AI Assistant gave me an estimate for {est['type_name']} "
            f"({est['pages_label']}), Add-ons: {addons_text}. Estimated Total: ₹{est['total_price']:,}."
        )
        return {
            "reply": (
                f"Here is your instant **AM Developers Estimate**:\n\n"
                f"• **Website Type:** {est['type_name']} (₹{est['base_price']:,})\n"
                f"• **Pages:** {est['pages_label']}" + (f" (+₹{est['pages_price']:,})" if est["pages_price"] else " (Included)") + "\n"
                f"• **Add-ons:** {addons_text}\n"
                f"• **Estimated Total:** **₹{est['total_price']:,}**\n"
                f"• **Delivery Timeline:** **{est['days_range']}**"
            ),
            "intent": "cost_estimate",
            "quick_replies": ["📞 Request Callback for This Quote", "💰 Compare All Packages", "📁 Show Portfolio"],
            "cards": [
                {
                    "type": "quote",
                    "title": est["type_name"],
                    "price": f"₹{est['total_price']:,}",
                    "timeline": est["days_range"],
                    "details": f"{est['pages_label']} • {addons_text}",
                    "wa_url": build_whatsapp_url(wa_msg),
                    "cta_label": "Book This Quote",
                }
            ],
        }

    # 5. Pricing & Packages intent
    if any(k in low for k in ("price", "pricing", "package", "packages", "plan", "plans", "cheap", "affordable", "starter", "growth", "charges", "fee")):
        return {
            "reply": (
                "Here are **AM Developers'** transparent, zero-hidden-fee packages:\n\n"
                "1. **Starter Package — ₹2,999** *(3–4 Days)*\n"
                "   1–3 pages, mobile responsive, WhatsApp chat, contact form, Google Maps, 30 days free support.\n"
                "2. **Growth / Pro — ₹5,499** *(4–5 Days — Most Popular)*\n"
                "   Up to 7 custom pages, local SEO & Search Console setup, speed optimization, 60 days priority support.\n"
                "3. **E-Commerce Store — ₹9,999** *(6–7 Days)*\n"
                "   Full product catalog, cart, UPI/Razorpay payments, WhatsApp checkout, admin panel, 90 days support.\n"
                "4. **Custom Web App — Starting ₹12,999** *(10+ Days)*\n"
                "   Python Flask + SQL Server dashboards, custom workflows, and automation."
            ),
            "intent": "pricing",
            "quick_replies": ["🧮 Estimate My Website Cost", "Which plan fits my business?", "📞 Request Callback"],
            "cards": [
                {
                    "type": "action",
                    "title": "View Full Pricing & Feature Matrix",
                    "subtitle": "Compare Starter, Growth/Pro & E-Commerce side by side",
                    "cta_label": "Open Pricing Page",
                    "cta_url": "/pricing",
                }
            ],
        }

    # 6. Portfolio / Past Work intent
    if any(k in low for k in ("portfolio", "work", "project", "projects", "example", "examples", "demo", "samples", "bakery", "fitness", "qr", "bistro", "logistics")):
        projects = database.get_all_projects()
        # Filter if a specific keyword matches
        matched = [
            p for p in projects
            if any(w in (p.get("title", "") + " " + p.get("category", "") + " " + p.get("description", "")).lower() for w in low.split() if len(w) > 3)
        ]
        showcase = (matched or projects)[:3]
        lines = ["Here are some of our featured live projects:\n"]
        cards = []
        for p in showcase:
            lines.append(f"• **{p['title']}** *({p['category']})* — {p.get('subtitle') or p.get('description', '')[:80]}")
            cards.append({
                "type": "project",
                "title": p["title"],
                "category": p["category"],
                "subtitle": p.get("subtitle") or "",
                "cta_label": "View Portfolio",
                "cta_url": "/portfolio",
            })

        return {
            "reply": "\n".join(lines) + "\n\nWould you like something similar built for your business?",
            "intent": "portfolio",
            "quick_replies": ["🧮 Estimate Similar Website", "📞 Request Callback", "💰 Pricing Packages"],
            "cards": cards,
        }

    # 7. Services / Tech stack / Support / Timelines / Contact
    if any(k in low for k in ("service", "services", "offer", "build", "tech", "stack", "python", "flask", "seo", "maintenance")):
        return {
            "reply": (
                "We specialize in fast, high-converting digital products built with **Python Flask**, **SQL Server / SQLite**, and modern **Bootstrap 5**:\n\n"
                "• **Corporate & Business Websites** *(from ₹2,999)*\n"
                "• **E-Commerce & Online Stores** with UPI/Razorpay & WhatsApp Checkout *(from ₹7,999)*\n"
                "• **Portfolio & Personal Branding Sites** *(from ₹2,999)*\n"
                "• **Custom Web Applications & Admin Dashboards** *(from ₹12,999)*\n"
                "• **Speed, SEO Optimization & Maintenance**"
            ),
            "intent": "services",
            "quick_replies": ["💰 Pricing Packages", "📁 Show Portfolio", "🧮 Estimate My Cost"],
            "cards": [
                {
                    "type": "action",
                    "title": "Explore All Services",
                    "subtitle": "See deliverables & our 5-step development process",
                    "cta_label": "View Services",
                    "cta_url": "/services",
                }
            ],
        }

    if any(k in low for k in ("time", "long", "days", "delivery", "fast", "deadline", "when")):
        return {
            "reply": (
                "We pride ourselves on rapid delivery without sacrificing quality:\n\n"
                "• **Starter Website:** 3 – 4 days\n"
                "• **Growth / Pro Website:** 4 – 5 days\n"
                "• **E-Commerce Store:** 6 – 7 days\n"
                "• **Custom Web App:** 10+ days depending on scope\n\n"
                "Want to lock in a launch date for your project?"
            ),
            "intent": "timeline",
            "quick_replies": ["📞 Request Callback", "🧮 Estimate My Cost", "💰 Pricing Packages"],
            "cards": [],
        }

    if any(k in low for k in ("whatsapp", "phone", "number", "email", "contact", "location", "hours", "support", "human", "founder")):
        return {
            "reply": (
                "You can reach the **AM Developers** founders directly:\n\n"
                "• **Primary Line (Technical Lead):** `8971987220` (Call / WhatsApp)\n"
                "• **Secondary Line (Client Success):** `7821964008` (Call / WhatsApp)\n"
                "• **Email:** `contact@amdevelopers.in`\n"
                "• **Hours:** Mon – Sat, 9:00 AM – 9:00 PM IST *(WhatsApp 7 days, typical reply < 10 mins)*"
            ),
            "intent": "contact_info",
            "quick_replies": ["📞 Request Callback", "💰 Pricing Packages", "🔍 Track My Inquiry"],
            "cards": [
                {
                    "type": "action",
                    "title": "Chat with Founder on WhatsApp",
                    "subtitle": "Line 1: 8971987220 • Reply under 10 minutes",
                    "cta_label": "Open WhatsApp",
                    "cta_url": build_whatsapp_url("Hi AM Developers, I'm chatting from your website and would like to discuss a project."),
                    "external": True,
                }
            ],
        }

    if any(k in low for k in ("hi", "hello", "hey", "good morning", "good evening", "good afternoon", "namaste", "help", "which plan", "recommend")):
        if "which plan" in low or "recommend" in low or "fit" in low:
            return {
                "reply": (
                    "I'd be happy to recommend the ideal plan! Just tell me:\n"
                    "1. What kind of **business** is this for? *(e.g. bakery, clinic, consultancy, gym, online store)*\n"
                    "2. Do you need **online payments / shopping cart**, or mainly **info & lead capture**?"
                ),
                "intent": "recommendation_prompt",
                "quick_replies": [
                    "Local business / clinic website",
                    "Online store with payments",
                    "Custom portal / web app",
                ],
                "cards": [],
            }
        return get_welcome_payload(page_context)

    # Business-type recommendation heuristic
    if any(k in low for k in ("clinic", "doctor", "salon", "consult", "lawyer", "local", "small business", "portfolio", "resume", "gym", "fitness")):
        return {
            "reply": (
                "For a service or local business, our **Growth / Pro Package (₹5,499)** or **Starter Package (₹2,999)** works best:\n\n"
                "• **Starter (₹2,999):** Great if you just need 1–3 clean pages with WhatsApp chat & Google Maps.\n"
                "• **Growth / Pro (₹5,499):** Recommended if you want up to 7 pages, **local Google SEO**, and higher lead conversion.\n\n"
                "Would you like a custom quote or a quick call with our team?"
            ),
            "intent": "business_recommendation",
            "quick_replies": ["📞 Request Callback", "🧮 Estimate 5-page business site with SEO", "📁 Show Portfolio"],
            "cards": [],
        }

    if any(k in low for k in ("online store", "sell", "products", "ecommerce", "shopify", "payments", "shop")):
        return {
            "reply": (
                "For selling products online, our **E-Commerce Store Package (₹9,999)** is built specifically to avoid marketplace commissions!\n\n"
                "It includes an unlimited product catalog, shopping cart, **UPI / Razorpay payments**, **1-click WhatsApp checkout**, and an **Admin Panel**—delivered in **6–7 days**."
            ),
            "intent": "ecommerce_recommendation",
            "quick_replies": ["📞 Request Callback", "Estimate E-commerce store with UPI", "📁 Show Star Bakery Demo"],
            "cards": [],
        }

    # General fallback with helpful navigation
    return {
        "reply": (
            "Got it! I want to make sure you get the exact answer you need. Here is how I can help right away:\n\n"
            "• Ask about **packages & pricing** *(from ₹2,999)*\n"
            "• Describe your project for an **instant cost & timeline estimate**\n"
            "• Share an **Inquiry ID** like `#1` to check status\n"
            "• Request a **callback** or connect directly on WhatsApp (`8971987220`)"
        ),
        "intent": "general_help",
        "quick_replies": DEFAULT_QUICK_REPLIES,
        "cards": [
            {
                "type": "lead_form_prompt",
                "title": "Need a Custom Answer?",
                "subtitle": "Leave your name & phone for a founder callback in < 10 mins",
            }
        ],
    }


def _build_llm_system_prompt(page_context):
    projects = database.get_all_projects()
    project_lines = "\n".join(
        f"- {p['title']} ({p['category']}): {p.get('subtitle') or p.get('description', '')[:120]}"
        for p in projects[:8]
    )
    return f"""You are the friendly, concise, helpful AI Customer Assistant for AM Developers, a modern web development agency.
Current visitor page: {page_context}

FACTS ABOUT AM DEVELOPERS (never invent prices or timelines outside these):
- Phone / WhatsApp Line 1 (Technical Lead): 8971987220
- Phone / WhatsApp Line 2 (Client Success): 7821964008
- Email: contact@amdevelopers.in
- Hours: Mon - Sat, 9:00 AM - 9:00 PM IST (WhatsApp 7 days, typical reply < 10 mins)
- Tech Stack: Python Flask, SQL Server / SQLite, Bootstrap 5, responsive UI, SEO optimization.

PACKAGES:
1. Starter Package: ₹2,999 | 1-3 pages | 3-4 days | mobile responsive, WhatsApp chat, contact form, Google Maps, 30 days free support.
2. Growth / Pro Package (Most Popular): ₹5,499 | Up to 7 pages | 4-5 days | custom neon/brand UI, local SEO & Search Console, speed boost, 60 days priority support.
3. E-Commerce Store: ₹9,999 | Full catalog + cart | 6-7 days | UPI/Razorpay payment gateway, 1-click WhatsApp checkout, admin panel, coupons, 90 days support.
4. Custom Web Application: Starting ₹12,999 | 10+ days | dashboards, portals, automation.

COST CALCULATOR ADD-ONS:
- Pages: 1-3 (included), 4-7 (+₹1,500, +1 day), 8-15 (+₹3,500, +2 days)
- Admin CMS Dashboard: +₹2,000 (+2 days)
- UPI & Online Payment Gateway: +₹1,500 (+1 day)
- Advanced SEO & Google My Business: +₹1,200 (+1 day)
- WhatsApp Sync & SSL/Speed Boost: Included FREE

PORTFOLIO PROJECTS:
{project_lines}

INSTRUCTIONS:
- Keep answers concise, warm, clear, and scannable with short bullet points.
- Recommend the right package or give an exact estimate using the numbers above.
- If the customer wants a callback or quote follow-up, invite them to share their name and phone number or click Request Callback.
"""


def _try_gemini_reply(history_rows, user_message, page_context):
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    try:
        from google import genai

        client = genai.Client(api_key=api_key)
        model_name = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip()
        transcript = []
        for row in history_rows[-10:]:
            speaker = "Customer" if row["role"] == "user" else "Assistant"
            transcript.append(f"{speaker}: {row['content']}")
        transcript.append(f"Customer: {user_message}")

        prompt = (
            _build_llm_system_prompt(page_context)
            + "\n\nCONVERSATION SO FAR:\n"
            + "\n".join(transcript)
            + "\n\nAssistant:"
        )
        response = client.models.generate_content(model=model_name, contents=prompt)
        text = (getattr(response, "text", None) or "").strip()
        return text or None
    except Exception as exc:
        print(f"[AI ASSISTANT] Gemini fallback triggered: {exc}")
        return None


def _try_openai_reply(history_rows, user_message, page_context):
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        return None
    try:
        from openai import OpenAI

        client = OpenAI(api_key=api_key)
        model_name = os.environ.get("OPENAI_MODEL", "gpt-4o-mini").strip()
        messages = [{"role": "system", "content": _build_llm_system_prompt(page_context)}]
        for row in history_rows[-10:]:
            messages.append({"role": row["role"], "content": row["content"]})
        messages.append({"role": "user", "content": user_message})

        completion = client.chat.completions.create(
            model=model_name,
            messages=messages,
            temperature=0.5,
            max_tokens=450,
        )
        text = (completion.choices[0].message.content or "").strip()
        return text or None
    except Exception as exc:
        print(f"[AI ASSISTANT] OpenAI fallback triggered: {exc}")
        return None


def generate_assistant_reply(session_row, user_message, page_context="/"):
    """
    Processes a customer chat message, stores both turns in SQL Server,
    and returns a structured JSON-ready response payload.
    """
    history_rows = database.get_assistant_messages(session_row["id"], limit=30)

    # Always run deterministic/structured engine first so lead capture, inquiry lookup,
    # and cost math remain exact and provide rich cards/quick_replies.
    structured = _built_in_reply(session_row, user_message, page_context=page_context)
    intent = structured.get("intent", "general")
    engine_mode = "built-in"

    # For open-ended questions (not mid-lead-capture or deterministic lookup/lead creation),
    # upgrade the prose reply with Gemini or OpenAI if an API key is configured.
    deterministic_intents = {
        "lead_collect_name",
        "lead_collect_phone",
        "lead_created",
        "lead_cancelled",
        "track_inquiry",
        "track_inquiry_not_found",
        "cost_estimate",
    }
    if intent not in deterministic_intents:
        llm_text = _try_gemini_reply(history_rows, user_message, page_context)
        if llm_text:
            structured["reply"] = llm_text
            engine_mode = "gemini"
        else:
            llm_text = _try_openai_reply(history_rows, user_message, page_context)
            if llm_text:
                structured["reply"] = llm_text
                engine_mode = "openai"

    structured["engine_mode"] = engine_mode

    # Persist both user message and assistant reply
    database.add_assistant_message(
        session_id=session_row["id"],
        role="user",
        content=user_message,
        intent=intent,
        engine_mode=engine_mode,
    )
    database.add_assistant_message(
        session_id=session_row["id"],
        role="assistant",
        content=structured["reply"],
        intent=intent,
        engine_mode=engine_mode,
        cards_json=json.dumps(structured.get("cards") or []),
        quick_replies_json=json.dumps(structured.get("quick_replies") or []),
    )

    return structured

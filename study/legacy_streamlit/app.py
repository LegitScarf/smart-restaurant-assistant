import os
import sys

import streamlit as st

# Allow importing sibling modules regardless of working directory
FRONTEND_DIR = os.path.dirname(os.path.abspath(__file__))
if FRONTEND_DIR not in sys.path:
    sys.path.insert(0, FRONTEND_DIR)

from api_client import MenuAPIClient
from styles import (
    inject_custom_css,
    render_api_inspector_banner,
    render_dish_card_visual,
    render_footer,
    render_hero_banner,
)

DEFAULT_CATEGORIES = ["Starter", "Main Course", "Dessert", "Beverage"]

st.set_page_config(
    page_title="CraveBite • Swiggy-Style Restaurant Menu",
    page_icon="🍽️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

inject_custom_css()

# Initialize session state
if "selected_category" not in st.session_state:
    st.session_state["selected_category"] = "All"
if "last_api_call" not in st.session_state:
    st.session_state["last_api_call"] = None
if "toast_msg" not in st.session_state:
    st.session_state["toast_msg"] = None

if st.session_state["toast_msg"]:
    st.toast(st.session_state["toast_msg"], icon="✅")
    st.session_state["toast_msg"] = None

client = MenuAPIClient()


def _save_last_call() -> None:
    if client.last_call:
        st.session_state["last_api_call"] = client.last_call


# ==================== CRUD MODALS (@st.dialog) ====================
@st.dialog("Add New Menu Dish")
def open_add_dialog() -> None:
    st.caption("Sends an HTTP **POST /menu** request to FastAPI and saves to `Database/menu.csv`.")
    with st.form("add_dish_form", clear_on_submit=False):
        name = st.text_input("Dish Name", placeholder="e.g., Paneer Tikka")
        cat_choice = st.selectbox("Category", DEFAULT_CATEGORIES + ["Other (Custom)"])
        custom_cat = ""
        if cat_choice == "Other (Custom)":
            custom_cat = st.text_input("Custom Category Name", placeholder="e.g., Snacks")
        price = st.number_input("Price (₹)", min_value=1.0, value=199.0, step=10.0)
        available = st.toggle("Available for ordering", value=True)
        submitted = st.form_submit_button("Add Dish to Menu", type="primary", use_container_width=True)

    if submitted:
        final_category = custom_cat.strip() if cat_choice == "Other (Custom)" else cat_choice
        if not name.strip():
            st.error("Please enter a valid dish name.")
            return
        if not final_category:
            st.error("Please enter a category name.")
            return

        ok, result, _ = client.create_item(name.strip(), final_category, price, available)
        _save_last_call()
        if ok:
            st.session_state["toast_msg"] = f"Added '{result['name']}' (ID #{result['id']})!"
            st.rerun()
        else:
            st.error(result)


@st.dialog("Edit Menu Dish")
def open_edit_dialog(item: dict) -> None:
    st.caption(f"Sends an HTTP **PUT /menu/{item['id']}** request to update this dish.")
    existing_cats = list(dict.fromkeys(DEFAULT_CATEGORIES + [item["category"]]))

    with st.form(f"edit_dish_form_{item['id']}", clear_on_submit=False):
        name = st.text_input("Dish Name", value=item["name"])
        category = st.selectbox("Category", existing_cats, index=existing_cats.index(item["category"]))
        price = st.number_input("Price (₹)", min_value=1.0, value=float(item["price"]), step=10.0)
        available = st.toggle("Available for ordering", value=bool(item["available"]))
        submitted = st.form_submit_button("Save Changes", type="primary", use_container_width=True)

    if submitted:
        if not name.strip():
            st.error("Dish name cannot be empty.")
            return

        ok, result, _ = client.update_item(item["id"], name.strip(), category, price, available)
        _save_last_call()
        if ok:
            st.session_state["toast_msg"] = f"Updated '{result['name']}' (ID #{result['id']})!"
            st.rerun()
        else:
            st.error(result)


@st.dialog("Delete Menu Dish")
def open_delete_dialog(item: dict) -> None:
    st.caption(f"Sends an HTTP **DELETE /menu/{item['id']}** request to FastAPI.")
    st.warning(
        f"Are you sure you want to remove **{item['name']}** (ID #{item['id']} • ₹{item['price']:,.2f}) from the menu?"
    )
    col_cancel, col_confirm = st.columns(2)
    with col_cancel:
        if st.button("Cancel", use_container_width=True):
            st.rerun()
    with col_confirm:
        if st.button("Confirm Delete", type="primary", use_container_width=True):
            ok, result, _ = client.delete_item(item["id"])
            _save_last_call()
            if ok:
                st.session_state["toast_msg"] = f"Deleted '{item['name']}' (ID #{item['id']})."
                st.rerun()
            else:
                st.error(result)


# ==================== HEALTH CHECK & STATS ====================
api_online, _, _ = client.check_health()
stats = {"total_items": 0, "avg_price": 0.0, "min_price": 0.0, "max_price": 0.0}
if api_online:
    stats_ok, stats_data, _ = client.get_stats(record=False)
    if stats_ok and isinstance(stats_data, dict):
        stats = stats_data

# Full-bleed Swiggy Orange Hero
render_hero_banner(api_online=api_online, stats=stats)

# Main Centered Workspace
_, main_col, _ = st.columns([0.05, 0.90, 0.05])

with main_col:
    if not api_online:
        st.markdown(
            """
            <div class="offline-card">
              <h3 style="color:#b91c1c; margin-top:0; font-weight:800;">FastAPI Backend is Offline</h3>
              <p style="color:#4d4d4d; font-size:0.95rem;">
                Start your local FastAPI server in another terminal, then click Retry below:
              </p>
              <code style="background:#02060c; color:#ffffff; padding:0.55rem 1rem; border-radius:10px; display:inline-block;">
                python -m uvicorn Backend.main:app --reload
              </code>
            </div>
            """,
            unsafe_allow_html=True,
        )
        _, retry_col, _ = st.columns([1, 1, 1])
        with retry_col:
            if st.button("Retry Connection", type="primary", use_container_width=True):
                st.rerun()
    else:
        # Fetch full menu once to discover all dynamic categories, plus filtered menu for display
        all_ok, all_items, _ = client.get_menu(category=None, record=False)
        existing_categories = (
            sorted({item["category"] for item in all_items}) if all_ok and isinstance(all_items, list) else []
        )
        filter_categories = ["All"] + list(dict.fromkeys(DEFAULT_CATEGORIES + existing_categories))

        # Keep selected_category valid if a custom category's last item was deleted
        if st.session_state["selected_category"] not in filter_categories:
            st.session_state["selected_category"] = "All"

        # ---- Top Control Bar: Search + Availability + Add New Dish CTA ----
        st.markdown('<div class="section-heading">Order our best menu options</div>', unsafe_allow_html=True)
        st.markdown(
            '<div class="section-sub">Filter by category, search dishes live, or add &amp; edit items in real time.</div>',
            unsafe_allow_html=True,
        )

        search_col, avail_col, add_col = st.columns([3.2, 1.3, 1.2], vertical_alignment="bottom")
        with search_col:
            search_query = st.text_input(
                "Search dishes",
                placeholder="Search dishes (e.g., Pizza, Soup, Coffee)...",
                label_visibility="collapsed",
            )
        with avail_col:
            avail_filter = st.selectbox(
                "Availability",
                ["All Items", "Available Only", "Sold Out Only"],
                label_visibility="collapsed",
            )
        with add_col:
            if st.button("+ Add New Dish", type="primary", use_container_width=True):
                open_add_dialog()

        # ---- Category Filter Pill Row ----
        pill_cols = st.columns(len(filter_categories))
        for idx, cat in enumerate(filter_categories):
            is_active = st.session_state["selected_category"] == cat
            with pill_cols[idx]:
                if st.button(
                    cat,
                    key=f"cat_pill_{cat}",
                    type="primary" if is_active else "secondary",
                    use_container_width=True,
                ):
                    st.session_state["selected_category"] = cat
                    client.get_menu(category=cat, record=True)
                    _save_last_call()
                    st.rerun()

        st.write("")

        # ---- Fetch Active Category Items from FastAPI ----
        should_record_initial = st.session_state["last_api_call"] is None
        menu_ok, menu_items, _ = client.get_menu(
            category=st.session_state["selected_category"],
            record=should_record_initial,
        )
        if should_record_initial:
            _save_last_call()

        if not menu_ok:
            st.error(menu_items)
        else:
            # Apply client-side search & availability refinement
            displayed_items = menu_items
            if search_query.strip():
                q = search_query.strip().lower()
                displayed_items = [
                    item
                    for item in displayed_items
                    if q in item["name"].lower() or q in item["category"].lower()
                ]
            if avail_filter == "Available Only":
                displayed_items = [item for item in displayed_items if item["available"]]
            elif avail_filter == "Sold Out Only":
                displayed_items = [item for item in displayed_items if not item["available"]]

            # ---- Section Header + Count ----
            active_label = (
                "All Menu Dishes"
                if st.session_state["selected_category"] == "All"
                else f"{st.session_state['selected_category']} Dishes"
            )
            st.markdown(
                f'<div class="section-heading">{active_label} ({len(displayed_items)})</div>',
                unsafe_allow_html=True,
            )

            # ---- 3-Column Swiggy Dish Card Grid ----
            if not displayed_items:
                with st.container(border=True):
                    st.markdown(
                        """
                        <div style="text-align:center; padding: 2rem 1rem;">
                          <h3 style="margin:0 0 0.4rem 0; font-weight:800; color:#02060c;">No dishes match your filter</h3>
                          <p style="margin:0; color:#686b78; font-size:0.92rem;">
                            Try clearing your search or add a fresh dish to this category.
                          </p>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                    _, empty_btn_col, _ = st.columns([1.2, 1, 1.2])
                    with empty_btn_col:
                        if st.button("+ Add a Dish Now", type="primary", use_container_width=True):
                            open_add_dialog()
            else:
                for row_start in range(0, len(displayed_items), 3):
                    row_items = displayed_items[row_start : row_start + 3]
                    cols = st.columns(3, gap="medium")
                    for col, item in zip(cols, row_items):
                        with col:
                            with st.container(border=True):
                                render_dish_card_visual(item)
                                btn_edit, btn_del = st.columns(2, gap="small")
                                with btn_edit:
                                    if st.button(
                                        "Edit",
                                        key=f"edit_{item['id']}",
                                        use_container_width=True,
                                    ):
                                        open_edit_dialog(item)
                                with btn_del:
                                    if st.button(
                                        "Delete",
                                        key=f"delete_{item['id']}",
                                        use_container_width=True,
                                    ):
                                        open_delete_dialog(item)

        # ---- Dark Charcoal Live API Inspector Strip ----
        if st.session_state["last_api_call"]:
            last_call = st.session_state["last_api_call"]
            render_api_inspector_banner(last_call)
            with st.expander("Inspect Request & JSON Response Details", expanded=False):
                req_col, res_col = st.columns(2)
                with req_col:
                    st.markdown("**Request Payload**")
                    if last_call.get("request_body") is not None:
                        st.json(last_call["request_body"])
                    else:
                        st.caption("No JSON body (GET / DELETE request)")
                with res_col:
                    st.markdown("**FastAPI JSON Response**")
                    st.json(last_call.get("response_body", {}))

# Full-bleed Swiggy Cool-Gray Footer
render_footer()

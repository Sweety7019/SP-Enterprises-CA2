"""Shared Streamlit UI helpers: styling, headers, flash messages, DB guard and generic master CRUD."""
import pandas as pd
import streamlit as st

import crud
import db

CSS = """
<style>
.block-container { padding-top: 1.6rem; padding-bottom: 2.5rem; max-width: 1300px; }
.dash-title { font-size: 2.05rem; font-weight: 800; color: #101828; margin-bottom: 2px; }
.dash-subtitle { font-size: 1.0rem; font-weight: 600; color: #344054; margin-bottom: 1.2rem; }
.section-title { font-size: 1.2rem; font-weight: 700; color: #101828; margin-top: 1.4rem; margin-bottom: 8px;
                 border-left: 4px solid #2563EB; padding-left: 10px; }
.kpi-row { display: flex; gap: 14px; flex-wrap: wrap; margin-bottom: 1.2rem; }
.kpi-card { background: #fff; border: 1px solid #E6E8EB; border-radius: 14px; padding: 16px 18px; flex: 1 1 165px;
            min-width: 155px; box-shadow: 0 1px 3px rgba(16,24,40,0.05); }
.kpi-label { font-size: 0.72rem; color: #667085; font-weight: 700; text-transform: uppercase; letter-spacing: .04em; margin-bottom: 8px; }
.kpi-value { font-size: 1.4rem; font-weight: 700; color: #101828; }
</style>
"""


def setup(title: str, subtitle: str):
    st.markdown(CSS, unsafe_allow_html=True)
    st.markdown(f"<div class='dash-title'>{title}</div><div class='dash-subtitle'>{subtitle}</div>", unsafe_allow_html=True)
    show_flash()
    try:                                  # fail early with a clear message if MySQL is unreachable
        db.fetch_df("SELECT 1")
    except Exception as exc:
        st.error(f"Could not connect to MySQL. Check .streamlit/secrets.toml and that MySQL is running.\n\nDetail: {exc}")
        st.stop()


def kpis(items):
    html = "<div class='kpi-row'>" + "".join(
        f"<div class='kpi-card'><div class='kpi-label'>{k}</div><div class='kpi-value'>{v}</div></div>" for k, v in items) + "</div>"
    st.markdown(html, unsafe_allow_html=True)


def section(title):
    st.markdown(f"<div class='section-title'>{title}</div>", unsafe_allow_html=True)


def flash(ok: bool, message: str):
    st.session_state["_flash"] = (ok, message)


def show_flash():
    item = st.session_state.pop("_flash", None)
    if item:
        (st.success if item[0] else st.error)(item[1], icon="✅" if item[0] else "⚠️")


def search_df(df: pd.DataFrame, term: str) -> pd.DataFrame:
    if not term:
        return df
    mask = df.astype(str).apply(lambda c: c.str.contains(term, case=False, regex=False, na=False)).any(axis=1)
    return df[mask]


def _widget(spec, key, default):
    col, label, kind, opt, _req = spec
    k = f"{key}_{col}"
    if kind == "text":
        return st.text_input(label, value=default or "", max_chars=opt, key=k)
    if kind == "select":
        return st.selectbox(label, opt, index=opt.index(default) if default in opt else 0, key=k)
    if kind == "int":
        return int(st.number_input(label, min_value=opt[0], max_value=opt[1], value=int(default or opt[0]), step=10, key=k))
    return float(st.number_input(label, min_value=float(opt[0]), max_value=float(opt[1]), value=float(default or 0.0), step=0.1, key=k))


def master_crud(entity: str, view_sql: str, view_title: str = "Records"):
    """Tabs: View/Search | Add | Edit | Delete for one master table (all against MySQL)."""
    ent = crud.ENTITIES[entity]
    pk, label = ent["pk"], ent["label"]
    df = db.fetch_df(view_sql)
    tab_view, tab_add, tab_edit, tab_del = st.tabs(["📋 View & Search", "➕ Add", "✏️ Edit", "🗑️ Delete"])

    with tab_view:
        term = st.text_input(f"Search {view_title.lower()}", placeholder="Type any name, ID, city...", key=f"{entity}_search")
        shown = search_df(df, term)
        st.caption(f"{len(shown):,} of {len(df):,} records")
        st.dataframe(shown, use_container_width=True, hide_index=True)

    with tab_add:
        with st.form(f"{entity}_add", clear_on_submit=True):
            vals = {f[0]: _widget(f, f"{entity}_add", None) for f in ent["fields"]}
            if st.form_submit_button(f"Add {label}", type="primary"):
                ok, msg = crud.create_row(entity, vals)
                flash(ok, msg)
                st.rerun()

    ids = df[pk].tolist()
    names = {r[pk]: f"{r[pk]} — {r[ent['name_col']]}" for _, r in df.iterrows()}
    with tab_edit:
        if not ids:
            st.info("No records to edit.")
        else:
            sel = st.selectbox(f"Select {label.lower()} to edit", ids, format_func=lambda i: names[i], key=f"{entity}_edit_sel")
            cur = df[df[pk] == sel].iloc[0]
            with st.form(f"{entity}_edit_{sel}"):
                vals = {f[0]: _widget(f, f"{entity}_edit_{sel}", cur[f[0]]) for f in ent["fields"]}
                if st.form_submit_button("Save changes", type="primary"):
                    ok, msg = crud.update_row(entity, sel, vals)
                    flash(ok, msg)
                    st.rerun()

    with tab_del:
        if not ids:
            st.info("No records to delete.")
        else:
            sel = st.selectbox(f"Select {label.lower()} to delete", ids, format_func=lambda i: names[i], key=f"{entity}_del_sel")
            n = crud.dependent_count(entity, sel)
            if n:
                st.warning(f"This {label.lower()} is used by {n} sales record(s) and cannot be deleted. "
                           "Delete or re-assign those sales first.")
            else:
                st.info("No sales reference this record, so it can be deleted safely.")
            confirm = st.checkbox("I understand this permanently deletes the record.", key=f"{entity}_del_ok_{sel}")
            if st.button(f"Delete {label}", type="primary", disabled=bool(n) or not confirm, key=f"{entity}_del_btn"):
                ok, msg = crud.delete_row(entity, sel)
                flash(ok, msg)
                st.rerun()

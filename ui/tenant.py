"""Multi-Tenant Workspace Configuration & Optional SaaS Access Gate."""

from __future__ import annotations

import os
from dataclasses import dataclass
import streamlit as st


@dataclass(frozen=True)
class TenantWorkspace:
    tenant_id: str
    name: str
    plan: str
    default_guideline: str
    can_simulate_policy: bool
    can_manage_api: bool
    description: str


TENANT_WORKSPACES: dict[str, TenantWorkspace] = {
    "Executive Pemprov DKI": TenantWorkspace(
        tenant_id="pemprov-dki",
        name="Executive Pemprov DKI",
        plan="Enterprise Gov",
        default_guideline="ISPU (KLHK)",
        can_simulate_policy=True,
        can_manage_api=True,
        description="Ringkasan eksekutif lintas stasiun AQMS, hotspot spasial, dan early warning 1–6 jam.",
    ),
    "DLH DKI Jakarta": TenantWorkspace(
        tenant_id="dlh-dki",
        name="DLH DKI Jakarta",
        plan="Municipal Ops",
        default_guideline="ISPU (KLHK)",
        can_simulate_policy=True,
        can_manage_api=True,
        description="Pemantauan 6 polutan SPKU/AQMS, kepatuhan ambang ISPU/WHO, dan atribusi SHAP.",
    ),
    "Dishub DKI Jakarta": TenantWorkspace(
        tenant_id="dishub-dki",
        name="Dishub DKI Jakarta",
        plan="Mobility Ops",
        default_guideline="ISPU (KLHK)",
        can_simulate_policy=True,
        can_manage_api=False,
        description="Analisis koridor lalu lintas 2 km, pola diurnal kemacetan, & simulator kebijakan lalu lintas.",
    ),
    "Research & Validation Lab": TenantWorkspace(
        tenant_id="research-lab",
        name="Research & Validation Lab",
        plan="Research Pro",
        default_guideline="WHO",
        can_simulate_policy=True,
        can_manage_api=True,
        description="Evaluasi model GAT-BiLSTM-AT & Transformer, audit 22 fitur, SHAP, dan PCMCI.",
    ),
}


def enforce_optional_saas_login() -> bool:
    """
    Lightweight SaaS access gate controlled by SAAS_AUTH_ENABLED=true in .env.
    Defaults to False so local / presentation demos load without friction.
    """
    if os.environ.get("SAAS_AUTH_ENABLED", "false").strip().lower() != "true":
        return True

    if st.session_state.get("saas_authenticated"):
        return True

    expected_token = os.environ.get("SAAS_ACCESS_TOKEN", "airjak-demo-2026")
    st.markdown(
        """
        <div class="saas-topbar">
          <div>
            <div class="saas-topbar-title">AI AIR-JAK — Workspace Sign In</div>
            <div class="saas-topbar-sub">Enter your organization access key to launch the air-quality intelligence platform.</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    with st.form("saas_login_form"):
        org = st.selectbox("Organization Workspace", list(TENANT_WORKSPACES.keys()))
        token = st.text_input("Workspace Access Key", type="password")
        submitted = st.form_submit_button("Sign In to Workspace", type="primary")
        if submitted:
            if token == expected_token:
                st.session_state["saas_authenticated"] = True
                st.session_state["saas_default_org"] = org
                st.rerun()
            else:
                st.error("Invalid workspace access key.")
    return False

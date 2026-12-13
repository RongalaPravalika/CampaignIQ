
import streamlit as st
import pandas as pd
import plotly.express as px
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DEVELOPER = "Pravalika Rongala"
COLLEGE = "Shri Vishnu Engineering College for Women"
BRANCH = "CSE (AI & DS)"

st.set_page_config(
    page_title="CampaignIQ | AI Marketing Intelligence",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==================== DASHBOARD DESIGN ====================

st.markdown("""
<style>

.stApp {
    background-color: #0f172a;
    color: #ffffff;
}

[data-testid="stHeader"] {
    background-color: #0f172a;
}

[data-testid="stSidebar"] {
    background-color: #111827;
    border-right: 1px solid #334155;
}

[data-testid="stSidebar"] * {
    color: #ffffff !important;
}

h1, h2, h3, h4, h5, h6,
p, label, li {
    color: #ffffff !important;
}

[data-testid="stMarkdownContainer"] {
    color: #ffffff !important;
}

[data-testid="stMetric"] {
    background: linear-gradient(
        135deg, #1e293b, #172554
    );
    padding: 22px;
    border-radius: 14px;
    border: 1px solid #334155;
    min-height: 120px;
}

[data-testid="stMetricLabel"],
[data-testid="stMetricLabel"] * {
    color: #ffffff !important;
    font-size: 15px !important;
}

[data-testid="stMetricValue"],
[data-testid="stMetricValue"] * {
    color: #60a5fa !important;
    font-weight: 700 !important;
}

[data-testid="stMetricDelta"] * {
    color: #ffffff !important;
}

[data-testid="stCaptionContainer"],
[data-testid="stCaptionContainer"] * {
    color: #ffffff !important;
}

[data-testid="stRadio"] label,
[data-testid="stRadio"] label * {
    color: #ffffff !important;
}

[data-testid="stWidgetLabel"] * {
    color: #ffffff !important;
}

[data-baseweb="select"] > div {
    background-color: #1e293b !important;
    color: #ffffff !important;
    border-color: #475569 !important;
}

[data-baseweb="select"] * {
    color: #ffffff !important;
}

[data-baseweb="popover"],
[data-baseweb="menu"],
[role="option"] {
    background-color: #1e293b !important;
    color: #ffffff !important;
}

[role="option"] * {
    color: #ffffff !important;
}

[data-testid="stTextInput"] input {
    background-color: #1e293b !important;
    color: #ffffff !important;
}

[data-testid="stExpander"] {
    background-color: #1e293b;
    border-radius: 10px;
    border: 1px solid #334155;
}

[data-testid="stExpander"] * {
    color: #ffffff !important;
}

[data-testid="stAlert"] {
    background-color: #1e293b;
    border: 1px solid #475569;
    border-radius: 10px;
}

[data-testid="stAlert"] * {
    color: #ffffff !important;
}

.stButton button,
.stDownloadButton button {
    background-color: #2563eb !important;
    color: #ffffff !important;
    border: none;
    border-radius: 8px;
    padding: 10px 20px;
}

.stButton button *,
.stDownloadButton button * {
    color: #ffffff !important;
}

.stButton button:hover,
.stDownloadButton button:hover {
    background-color: #1d4ed8 !important;
}

[data-testid="stTabs"] button * {
    color: #ffffff !important;
}

hr {
    border-color: #334155 !important;
}

.hero {
    background: linear-gradient(
        120deg, #172554, #1e3a8a, #0f172a
    );
    border: 1px solid #334155;
    padding: 30px;
    border-radius: 16px;
    margin-bottom: 25px;
}

.hero h1 {
    color: #ffffff !important;
    font-size: 38px;
    margin: 0;
}

.hero p {
    color: #ffffff !important;
    font-size: 16px;
    margin-top: 10px;
}

.insight-box {
    background-color: #1e293b;
    border-left: 5px solid #60a5fa;
    padding: 20px;
    border-radius: 10px;
    color: #ffffff;
    margin-bottom: 15px;
}

.footer {
    text-align: center;
    color: #ffffff;
    padding: 15px;
    font-size: 13px;
    line-height: 1.8;
}

</style>
""", unsafe_allow_html=True)


# ==================== DATA LOADING ====================

@st.cache_data
def load_data(output_modified, request_modified):

    output = pd.read_csv(ROOT / "output.csv")

    requests = pd.read_csv(
        ROOT / "dataset" / "marketing_requests.csv"
    )

    return output.merge(
        requests,
        on="case_id",
        how="left",
        validate="one_to_one"
    )


def parse_json(value):

    if isinstance(value, list):
        return value

    try:
        result = json.loads(value)

        return result if isinstance(result, list) else []

    except (TypeError, ValueError):
        return []


def money(value):

    try:
        if pd.isna(value):
            return "N/A"

        return f"${float(value):,.2f}"

    except (TypeError, ValueError):
        return "N/A"


def metric_value(metric):

    value = metric.get("value")

    if value is None:
        return "Pending / Unavailable"

    if isinstance(value, (float, int)):
        value = round(value, 4)

    return f"{value} {metric.get('unit', '')}"


def allocated_amount(value):

    return sum(
        float(item.get("allocation_usd", 0))
        for item in parse_json(value)
    )


def style_chart(fig):

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#0f172a",
        plot_bgcolor="#1e293b",
        font=dict(
            color="#ffffff",
            size=13
        ),
        title_font=dict(
            color="#ffffff",
            size=20
        ),
        legend=dict(
            font=dict(color="#ffffff")
        ),
        margin=dict(
            l=30,
            r=30,
            t=65,
            b=30
        )
    )

    fig.update_xaxes(
        tickfont=dict(color="#ffffff"),
        title_font=dict(color="#ffffff"),
        gridcolor="#334155"
    )

    fig.update_yaxes(
        tickfont=dict(color="#ffffff"),
        title_font=dict(color="#ffffff"),
        gridcolor="#334155"
    )

    return fig


output_path = ROOT / "output.csv"

request_path = (
    ROOT / "dataset" / "marketing_requests.csv"
)

if not output_path.exists():

    st.error("output.csv was not found.")
    st.stop()

if not request_path.exists():

    st.error("Marketing requests dataset was not found.")
    st.stop()


try:

    df = load_data(
        output_path.stat().st_mtime,
        request_path.stat().st_mtime
    )

except Exception as error:

    st.error(f"Unable to load project data: {error}")
    st.stop()


if df.empty:

    st.warning("No marketing results are available.")
    st.stop()


df["allocated_usd"] = df[
    "allocations_json"
].apply(allocated_amount)

df["unallocated_budget_usd"] = pd.to_numeric(
    df["unallocated_budget_usd"],
    errors="coerce"
)


# ==================== EVALUATION DATA ====================

checkpoint_path = (
    ROOT / "code" / "evaluation" /
    "scored_checkpoint.json"
)

records = {}

if checkpoint_path.exists():

    try:

        with checkpoint_path.open(
            encoding="utf-8"
        ) as file:

            records = json.load(file)

    except (OSError, ValueError):

        st.warning("Unable to load evaluation checkpoint.")


passed = sum(
    record.get("evaluation", {}).get("verdict") == "PASS"
    for record in records.values()
)

failed = sum(
    record.get("evaluation", {}).get("verdict") == "FAIL"
    for record in records.values()
)

pass_rate = (
    passed / len(records) * 100
    if records else 0
)

pass_rate_text = (
    f"{pass_rate:.1f}%"
    if records else "N/A"
)

total_allocated = df["allocated_usd"].sum()

total_unallocated = df[
    "unallocated_budget_usd"
].sum()


# ==================== SIDEBAR ====================

st.sidebar.markdown("# 📊 CampaignIQ")

st.sidebar.markdown(
    "**AI Marketing Intelligence Platform**"
)

st.sidebar.divider()

page = st.sidebar.radio(
    "MAIN NAVIGATION",
    [
        "🏠 Overview",
        "📈 Campaign Analysis",
        "🤖 AI Recommendations",
        "📋 Evaluation Report",
        "ℹ️ About Project"
    ]
)

st.sidebar.divider()

st.sidebar.markdown("### System Information")

st.sidebar.markdown(
    f"**Processed Requests:** {len(df)}"
)

st.sidebar.markdown(
    f"**Local Pass Rate:** {pass_rate_text}"
)

st.sidebar.markdown(
    "**AI Engine:** Google Gemini"
)

st.sidebar.markdown(
    "**Mode:** Saved Results"
)

st.sidebar.success(
    "Project Data Loaded Successfully"
)

st.sidebar.divider()

st.sidebar.markdown("### Developed By")

st.sidebar.markdown(f"**{DEVELOPER}**")

st.sidebar.markdown(COLLEGE)

st.sidebar.markdown(f"**Branch:** {BRANCH}")

st.sidebar.caption(
    "Artificial Intelligence & Data Science"
)


# ==================== HEADER ====================

st.markdown("""
<div class="hero">
    <h1>CampaignIQ</h1>
    <p>
        AI-Powered Marketing Campaign Intelligence
        and Budget Optimization Platform
    </p>
    
</div>
""", unsafe_allow_html=True)


# ==================== OVERVIEW ====================

if page == "🏠 Overview":

    st.subheader("Project Performance Overview")

    a, b, c, d = st.columns(4)

    a.metric(
        "Requests Processed",
        f"{len(df):,}"
    )

    b.metric(
        "Local Evaluation Pass Rate",
        pass_rate_text
    )

    c.metric(
        "Passed Cases",
        passed if records else "N/A"
    )

    d.metric(
        "Failed Cases",
        failed if records else "N/A"
    )

    st.write("")

    a, b, c = st.columns(3)

    a.metric(
        "Total Campaigns",
        df["campaign_id"].nunique()
    )

    b.metric(
        "Recommended Investment",
        money(total_allocated)
    )

    c.metric(
        "Unallocated Budget",
        money(total_unallocated)
    )

    st.caption(
        "Budget totals represent independent marketing "
        "scenarios, not actual advertising expenditure."
    )

    st.divider()

    left, right = st.columns(2)

    with left:

        budget_data = pd.DataFrame({
            "Category": [
                "Allocated",
                "Unallocated"
            ],
            "Amount": [
                total_allocated,
                total_unallocated
            ]
        })

        fig = px.pie(
            budget_data,
            names="Category",
            values="Amount",
            hole=0.65,
            title="Overall Budget Distribution",
            color="Category",
            color_discrete_map={
                "Allocated": "#60a5fa",
                "Unallocated": "#f59e0b"
            }
        )

        fig.update_traces(
            textposition="inside",
            textinfo="percent",
            textfont_color="#ffffff"
        )

        st.plotly_chart(
            style_chart(fig),
            use_container_width=True
        )

    with right:

        objective_data = (
            df["objective"]
            .value_counts()
            .rename_axis("Objective")
            .reset_index(name="Requests")
        )

        objective_data["Objective"] = (
            objective_data["Objective"]
            .str.replace("_", " ")
            .str.title()
        )

        fig = px.bar(
            objective_data,
            x="Objective",
            y="Requests",
            color="Objective",
            text="Requests",
            title="Marketing Objectives",
            color_discrete_sequence=[
                "#60a5fa",
                "#34d399",
                "#a78bfa"
            ]
        )

        fig.update_traces(
            textposition="outside",
            textfont_color="#ffffff"
        )

        st.plotly_chart(
            style_chart(fig),
            use_container_width=True
        )

    st.subheader("Campaign Budget Analysis")

    campaign_summary = (
        df.groupby("campaign_id", as_index=False)
        .agg(
            Allocated=("allocated_usd", "sum"),
            Unallocated=("unallocated_budget_usd", "sum")
        )
    )

    fig = px.bar(
        campaign_summary,
        x="campaign_id",
        y=["Allocated", "Unallocated"],
        barmode="stack",
        title="Budget Allocation by Campaign",
        color_discrete_sequence=[
            "#60a5fa",
            "#f59e0b"
        ]
    )

    st.plotly_chart(
        style_chart(fig),
        use_container_width=True
    )

    st.subheader("All Marketing Requests")

    search = st.text_input(
        "Search by Case ID or Campaign ID",
        placeholder="Enter case ID or campaign ID"
    )

    display_df = df.copy()

    if search:

        display_df = display_df[
            display_df["case_id"].astype(str).str.contains(
                search,
                case=False,
                regex=False
            )
            |
            display_df["campaign_id"].astype(str).str.contains(
                search,
                case=False,
                regex=False
            )
        ]

    st.dataframe(
        display_df[
            [
                "case_id",
                "campaign_id",
                "objective",
                "budget_usd",
                "allocated_usd",
                "unallocated_budget_usd"
            ]
        ],
        use_container_width=True,
        hide_index=True
    )


# ==================== CAMPAIGN SELECTION ====================

elif page in [
    "📈 Campaign Analysis",
    "🤖 AI Recommendations"
]:

    st.subheader("Select Marketing Campaign")

    left, right = st.columns(2)

    with left:

        campaign = st.selectbox(
            "Campaign ID",
            sorted(
                df["campaign_id"]
                .dropna()
                .unique()
            )
        )

    campaign_df = df[
        df["campaign_id"] == campaign
    ]

    if campaign_df.empty:

        st.warning("No requests available for this campaign.")
        st.stop()

    with right:

        case_id = st.selectbox(
            "Marketing Request",
            campaign_df["case_id"].tolist()
        )

    row = campaign_df[
        campaign_df["case_id"] == case_id
    ].iloc[0]

    allocations = parse_json(
        row["allocations_json"]
    )

    metrics = parse_json(
        row["decision_metrics_json"]
    )

    recommendations = parse_json(
        row["creative_recommendations_json"]
    )

    comparisons = parse_json(
        row["comparisons_json"]
    )

    evidence = parse_json(
        row["evidence_refs_json"]
    )

    st.subheader("Client Marketing Request")

    st.info(str(row["question"]))

    a, b, c = st.columns(3)

    a.metric(
        "Available Budget",
        money(row["budget_usd"])
    )

    b.metric(
        "Recommended Allocation",
        money(row["allocated_usd"])
    )

    c.metric(
        "Unallocated Budget",
        money(row["unallocated_budget_usd"])
    )

    st.write(
        "**Campaign Objective:**",
        str(row["objective"]).replace("_", " ").title()
    )

    st.write(
        "**Reporting Cutoff:**",
        str(row.get("as_of", "Unavailable"))
    )

    st.write(
        "**Decision Deadline:**",
        str(row.get("decision_deadline", "Unavailable"))
    )

    st.divider()


    # ==================== CAMPAIGN ANALYSIS ====================

    if page == "📈 Campaign Analysis":

        st.subheader("Recommended Budget Allocation")

        allocation_rows = []

        for item in allocations:

            scope = item.get("scope") or {}

            allocation_rows.append({
                "Advertisement": item.get(
                    "ad_variant_id"
                ),
                "Scope": scope.get(
                    "scope_id"
                ),
                "Allocation USD": float(
                    item.get("allocation_usd", 0)
                )
            })

        if allocation_rows:

            allocation_df = pd.DataFrame(
                allocation_rows
            )

            left, right = st.columns(2)

            with left:

                fig = px.bar(
                    allocation_df,
                    x="Advertisement",
                    y="Allocation USD",
                    color="Scope",
                    text_auto=True,
                    title="Recommended Investment",
                    color_discrete_sequence=[
                        "#60a5fa",
                        "#34d399",
                        "#a78bfa"
                    ]
                )

                st.plotly_chart(
                    style_chart(fig),
                    use_container_width=True
                )

            with right:

                fig = px.pie(
                    allocation_df,
                    names="Advertisement",
                    values="Allocation USD",
                    hole=0.65,
                    title="Advertisement Budget Share",
                    color_discrete_sequence=[
                        "#60a5fa",
                        "#34d399",
                        "#a78bfa"
                    ]
                )

                st.plotly_chart(
                    style_chart(fig),
                    use_container_width=True
                )

            st.dataframe(
                allocation_df,
                hide_index=True,
                use_container_width=True
            )

        else:

            st.warning(
                "The agent did not recommend any "
                "additional advertising investment."
            )

        st.divider()

        st.subheader("Advertisement Performance")

        metric_rows = []

        for item in metrics:

            primary = item.get("primary") or {}
            secondary = item.get("secondary") or {}
            scope = item.get("scope") or {}

            verdict = secondary.get("meets_limit")

            if verdict is True:
                constraint = "PASS"

            elif verdict is False:
                constraint = "FAIL"

            else:
                constraint = "PENDING / UNKNOWN"

            metric_rows.append({
                "Advertisement": item.get(
                    "ad_variant_id"
                ),
                "Scope": scope.get(
                    "scope_id"
                ),
                "Historical / Reported Spend": item.get(
                    "spend_usd"
                ),
                "Qualifying Outcomes": item.get(
                    "qualifying_outcomes"
                ),
                "Primary Metric": primary.get(
                    "name"
                ),
                "Primary Value": metric_value(
                    primary
                ),
                "Primary Status": primary.get(
                    "status"
                ),
                "Secondary Metric": secondary.get(
                    "name"
                ),
                "Secondary Value": metric_value(
                    secondary
                ),
                "Secondary Status": secondary.get(
                    "status"
                ),
                "Secondary Limit": secondary.get(
                    "limit"
                ),
                "Constraint": constraint
            })

        if metric_rows:

            metric_df = pd.DataFrame(metric_rows)

            st.dataframe(
                metric_df,
                use_container_width=True,
                hide_index=True
            )

            constraint_data = (
                metric_df["Constraint"]
                .value_counts()
                .rename_axis("Status")
                .reset_index(name="Advertisements")
            )

            fig = px.bar(
                constraint_data,
                x="Status",
                y="Advertisements",
                color="Status",
                text="Advertisements",
                title="Secondary Constraint Results",
                color_discrete_map={
                    "PASS": "#22c55e",
                    "FAIL": "#ef4444",
                    "PENDING / UNKNOWN": "#f59e0b"
                }
            )

            st.plotly_chart(
                style_chart(fig),
                use_container_width=True
            )

        else:

            st.info("No decision metrics available.")

        st.subheader("🤖 AI Decision Explanation")

        st.success(str(row["rationale"]))

        record = records.get(case_id, {})

        evaluation = record.get("evaluation", {})

        if evaluation:

            a, b = st.columns(2)

            a.metric(
                "Local Evaluation Verdict",
                evaluation.get("verdict", "N/A")
            )

            b.metric(
                "Local Evaluation Score",
                evaluation.get("score", "N/A")
            )


    # ==================== AI RECOMMENDATIONS ====================

    else:

        st.subheader("🤖 AI Creative Recommendations")

        if not recommendations:

            st.info(
                "No creative changes were recommended "
                "for this marketing request."
            )

        for index, item in enumerate(
            recommendations,
            start=1
        ):

            with st.expander(
                f"Creative Recommendation {index}",
                expanded=True
            ):

                st.markdown(
                    f"**Advertisement:** "
                    f"{item.get('ad_variant_id')}"
                )

                st.markdown(
                    f"**Creative Element:** "
                    f"{item.get('element')}"
                )

                st.markdown(
                    f"**Recommended Change:** "
                    f"{item.get('proposed_change')}"
                )

                st.markdown(
                    f"**Supporting Reference:** "
                    f"{item.get('reference')}"
                )

        st.divider()

        st.subheader("A/B Testing and Comparisons")

        if comparisons:

            for index, item in enumerate(
                comparisons,
                start=1
            ):

                with st.expander(
                    f"Comparison {index}",
                    expanded=True
                ):

                    st.write(
                        "**Status:**",
                        item.get("status")
                    )

                    st.write(
                        "**Comparison ID:**",
                        item.get("comparison_id")
                    )

                    st.write(
                        "**Compared Advertisements:**",
                        item.get("arms")
                    )

                    st.write(
                        "**Changed Elements:**",
                        item.get("varied")
                    )

                    st.write(
                        "**Controlled Elements:**",
                        item.get("held_fixed")
                    )

                    if item.get("finding"):

                        st.info(
                            str(item["finding"])
                        )

                    if item.get("decision_rule"):

                        st.info(
                            str(item["decision_rule"])
                        )

                    st.markdown("**Complete Comparison Data**")

                    st.json(item)

        else:

            st.info(
                "No comparison was included "
                "for this request."
            )

        st.divider()

        st.subheader("Supporting Evidence")

        if evidence:

            st.dataframe(
                pd.DataFrame(evidence),
                hide_index=True,
                use_container_width=True
            )

        else:

            st.info("No evidence references available.")

        st.subheader("Final AI Recommendation")

        st.success(str(row["rationale"]))

    case_output = {
        "case_id": case_id,
        "allocations": allocations,
        "unallocated_budget_usd": (
            float(row["unallocated_budget_usd"])
            if pd.notna(row["unallocated_budget_usd"])
            else None
        ),
        "decision_metrics": metrics,
        "creative_recommendations": recommendations,
        "comparisons": comparisons,
        "evidence_refs": evidence,
        "rationale": str(row["rationale"])
    }

    st.download_button(
        "Download Campaign Report",
        data=json.dumps(
            case_output,
            indent=4,
            ensure_ascii=False
        ),
        file_name=f"{case_id}_report.json",
        mime="application/json"
    )


# ==================== EVALUATION REPORT ====================

elif page == "📋 Evaluation Report":

    st.subheader("Automated Project Evaluation")

    a, b, c, d = st.columns(4)

    a.metric(
        "Evaluated Requests",
        len(records)
    )

    b.metric(
        "Passed",
        passed if records else "N/A"
    )

    c.metric(
        "Failed",
        failed if records else "N/A"
    )

    d.metric(
        "Local Pass Rate",
        pass_rate_text
    )

    if records:

        left, right = st.columns(2)

        with left:

            evaluation_data = pd.DataFrame({
                "Result": [
                    "PASS",
                    "FAIL",
                    "OTHER"
                ],
                "Cases": [
                    passed,
                    failed,
                    len(records) - passed - failed
                ]
            })

            fig = px.pie(
                evaluation_data,
                names="Result",
                values="Cases",
                hole=0.72,
                title="Local Evaluation Results",
                color="Result",
                color_discrete_map={
                    "PASS": "#22c55e",
                    "FAIL": "#ef4444",
                    "OTHER": "#f59e0b"
                }
            )

            fig.add_annotation(
                text=pass_rate_text,
                x=0.5,
                y=0.5,
                showarrow=False,
                font=dict(
                    size=30,
                    color="#ffffff"
                )
            )

            st.plotly_chart(
                style_chart(fig),
                use_container_width=True
            )

        usage = [
            record.get("usage", {})
            for record in records.values()
        ]

        input_tokens = sum(
            item.get("input_tokens", 0) or 0
            for item in usage
        )

        output_tokens = sum(
            item.get("output_tokens", 0) or 0
            for item in usage
        )

        thinking_tokens = sum(
            item.get("thinking_tokens", 0) or 0
            for item in usage
        )

        total_tokens = sum(
            item.get("total_tokens", 0) or 0
            for item in usage
        )

        with right:

            token_data = pd.DataFrame({
                "Type": [
                    "Input",
                    "Output",
                    "Thinking"
                ],
                "Tokens": [
                    input_tokens,
                    output_tokens,
                    thinking_tokens
                ]
            })

            fig = px.pie(
                token_data,
                names="Type",
                values="Tokens",
                hole=0.6,
                title="Recorded AI Token Consumption",
                color_discrete_sequence=[
                    "#60a5fa",
                    "#34d399",
                    "#a78bfa"
                ]
            )

            st.plotly_chart(
                style_chart(fig),
                use_container_width=True
            )

        st.subheader("AI Model Token Usage")

        a, b, c = st.columns(3)

        a.metric(
            "Input Tokens",
            f"{input_tokens:,}"
        )

        b.metric(
            "Output Tokens",
            f"{output_tokens:,}"
        )

        c.metric(
            "Total Recorded Tokens",
            f"{total_tokens:,}"
        )

        st.caption(
            "Recorded usage covers retained execution records. "
            "Actual API billing costs have not been verified."
        )

        st.divider()

        st.subheader("Individual Evaluation Results")

        results = []

        for case_id, record in records.items():

            evaluation = record.get(
                "evaluation", {}
            )

            results.append({
                "Case ID": case_id,
                "Verdict": evaluation.get(
                    "verdict"
                ),
                "Score": evaluation.get(
                    "score"
                )
            })

        result_df = pd.DataFrame(results)

        verdict_filter = st.selectbox(
            "Filter Evaluation Results",
            ["All", "PASS", "FAIL"]
        )

        if verdict_filter != "All":

            result_df = result_df[
                result_df["Verdict"] == verdict_filter
            ]

        st.dataframe(
            result_df,
            hide_index=True,
            use_container_width=True
        )

    else:

        st.warning(
            "Evaluation checkpoint was not found."
        )

    st.info(
        "These results are from the project's custom "
        "local evaluator."
    )

    st.subheader("Download Project Reports")

    a, b, c = st.columns(3)

    with a:

        st.download_button(
            "Download Output CSV",
            data=output_path.read_bytes(),
            file_name="output.csv",
            mime="text/csv"
        )

    evaluation_report = (
        ROOT / "code" / "evaluation" /
        "evaluation.md"
    )

    usage_report = (
        ROOT / "code" / "evaluation" /
        "usage_report.md"
    )

    with b:

        if evaluation_report.exists():

            st.download_button(
                "Download Evaluation Report",
                data=evaluation_report.read_bytes(),
                file_name="evaluation.md",
                mime="text/plain"
            )

    with c:

        if usage_report.exists():

            st.download_button(
                "Download Token Usage Report",
                data=usage_report.read_bytes(),
                file_name="usage_report.md",
                mime="text/plain"
            )


# ==================== ABOUT PROJECT ====================

else:

    st.header("About CampaignIQ")

    st.markdown(f"""
    ### AI-Powered Marketing Campaign Intelligence Agent

    **Developer:** {DEVELOPER}

    **College:** {COLLEGE}

    **Department:** Computer Science and Engineering

    **Specialization:** Artificial Intelligence & Data Science

    **Branch:** {BRANCH}

    

    ### Project Objective

    CampaignIQ is an intelligent decision-support system
    designed to analyze marketing campaign performance
    and recommend optimized advertising budget allocations.

    The system combines generative artificial intelligence,
    database retrieval, mathematical calculations and
    automated evaluation.

    ### Problem Statement

    Businesses run advertisements across multiple locations,
    platforms and audiences. Identifying successful campaigns
    and allocating budgets manually can be time-consuming.

    CampaignIQ automates the analysis and provides
    evidence-based marketing recommendations.

    ### Technologies Used

    - Python
    - Google Gemini API
    - Generative AI
    - SQLite
    - OpenCV
    - Pillow
    - Pandas
    - NumPy
    - Streamlit
    - Plotly
    - Prompt Engineering

    ### Key Features

    - Marketing campaign analysis
    - Advertisement image and video frame analysis
    - Automated performance calculations
    - Constraint-based budget optimization
    - A/B testing analysis
    - Creative improvement recommendations
    - Evidence-based decision generation
    - Automated evaluation and validation
    - Parallel request processing
    - Token usage tracking
    """)

    st.subheader("System Architecture")

    stages = [
        "1. Marketing Request",
        "2. SQLite Data Retrieval",
        "3. Performance and Creative Analysis",
        "4. Baseline Budget Optimization",
        "5. Google Gemini AI Reasoning",
        "6. Decision Correction and Validation",
        "7. Final Structured Output",
        "8. Interactive Dashboard"
    ]

    for stage in stages:

        st.markdown(
            f'<div class="insight-box">{stage}</div>',
            unsafe_allow_html=True
        )

    st.subheader("Project Achievements")

    a, b, c = st.columns(3)

    a.metric(
        "Requests Processed",
        len(df)
    )

    b.metric(
        "Local Pass Rate",
        pass_rate_text
    )

    c.metric(
        "Campaigns Analyzed",
        df["campaign_id"].nunique()
    )

    st.subheader("Future Scope")

    st.markdown("""
    - Integration with Google Ads and Meta Ads APIs.
    - Real-time campaign monitoring.
    - Live AI-powered campaign analysis.
    - Predictive marketing performance models.
    - Automated marketing reports.
    - Human-approved advertising decisions.
    """)

    st.info(
        "This dashboard displays previously generated "
        "AI results. It does not make additional Gemini "
        "API calls or execute real advertising purchases."
    )


# ==================== FOOTER ====================

st.divider()

st.markdown(f"""
<div class="footer">
    <strong>CampaignIQ</strong>
    <br>
    Developed by {DEVELOPER}
    <br>
    {COLLEGE}
    <br>
    {BRANCH}
    <br>
    AI-Powered Marketing Intelligence Platform
    
</div>
""", unsafe_allow_html=True)

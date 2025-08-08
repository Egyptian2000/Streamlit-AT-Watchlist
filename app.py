
import streamlit as st
import pandas as pd
import numpy as np
from io import BytesIO
from calc import run_model, COMPONENT_COLS, normalize_weights

st.set_page_config(page_title="Portfolio Sizer", layout="wide")

st.title("Portfolio Sizer — No-Code Dashboard")

with st.sidebar:
    st.header("1) Load / Start")
    uploaded = st.file_uploader("Upload Excel (optional)", type=["xlsx"])

    st.caption("If you don't upload, you'll start with a minimal template you can edit here.")

    st.header("2) Portfolio Parameters")
    top_n = st.number_input("Top N positions", min_value=1, max_value=100, value=12, step=1)
    min_pos = st.number_input("Min position (%)", min_value=0.0, max_value=100.0, value=3.0, step=0.25) / 100.0
    max_pos = st.number_input("Max position (%)", min_value=0.0, max_value=100.0, value=10.0, step=0.25) / 100.0
    k_offset = st.number_input("Confidence offset (K2)", value=-40.0, step=1.0)

    st.header("3) Advanced")
    show_weights = st.checkbox("Edit component weights (AC2..AM2)", value=False)
    normalize_final = st.checkbox("Normalize final weights to 100%", value=False)

# --- Initialize default dataframes (if no upload) ---
def default_assets():
    rows = [
        {"asset_id": 1, "asset_name": "Asset 1"},
        {"asset_id": 2, "asset_name": "Asset 2"},
        {"asset_id": 3, "asset_name": "Asset 3"},
    ]
    df = pd.DataFrame(rows)
    for c in COMPONENT_COLS:
        df[c] = 3.0
    return df

def default_cases(assets):
    recs = []
    for aid in assets["asset_id"]:
        recs.extend([
            {"asset_id": aid, "case_label": "Bear", "prob": 0.2, "irr": -0.05},
            {"asset_id": aid, "case_label": "Base", "prob": 0.6, "irr": 0.12},
            {"asset_id": aid, "case_label": "Bull", "prob": 0.2, "irr": 0.25},
        ])
    return pd.DataFrame(recs)

def try_load_excel(file):
    try:
        import openpyxl
        wb = openpyxl.load_workbook(file, data_only=True)
        ws = wb[" Library"] if " Library" in wb.sheetnames else wb.active
        # Parse blocks of 3 rows starting at row 5 until a large empty gap
        assets, cases = [], []
        row = 5
        aid = 1
        empty_streak = 0
        while row < ws.max_row:
            # Read probabilities/IRRs for 3 rows
            U = [ws.cell(row=row+i, column=21).value for i in range(3)]   # U=21
            V = [ws.cell(row=row+i, column=22).value for i in range(3)]   # V=22
            # If the three rows are all empty for U/V, count empty streak
            if all((u in (None, "") and v in (None, "")) for u, v in zip(U, V)):
                empty_streak += 1
                if empty_streak > 10:   # stop after long gap
                    break
                row += 3
                continue
            empty_streak = 0
            # Asset name in B
            name = ws.cell(row=row, column=2).value
            if not isinstance(name, str) or name.strip() == "":
                name = f"Asset {aid}"
            # Component scores AC..AM (29..39)
            comps = []
            for col in range(29, 40):
                val = ws.cell(row=row, column=col).value
                comps.append(float(val) if isinstance(val, (int, float)) else 3.0)
            comp_map = {COMPONENT_COLS[i]: comps[i] for i in range(len(COMPONENT_COLS))}

            arow = {"asset_id": aid, "asset_name": name}
            arow.update(comp_map)
            assets.append(arow)
            # Cases
            labels = ["Bear","Base","Bull"]
            for i in range(3):
                prob = U[i] if isinstance(U[i], (int,float)) else 0.0
                irr  = V[i] if isinstance(V[i], (int,float)) else 0.0
                cases.append({"asset_id": aid, "case_label": labels[i], "prob": float(prob), "irr": float(irr)})
            aid += 1
            row += 3

        # Global params (if present)
        # G94: Top N
        try:
            top_n_xl = ws.cell(row=94, column=7).value
            if isinstance(top_n_xl, (int,float)) and top_n_xl:
                st.sidebar.info(f"Loaded Top-N from Excel: {int(top_n_xl)}")
        except Exception:
            pass

        # K2: offset
        try:
            k2 = ws.cell(row=2, column=11).value  # K2
            if isinstance(k2, (int,float)):
                st.sidebar.info(f"Loaded K2 offset from Excel: {k2}")
        except Exception:
            pass

        return pd.DataFrame(assets), pd.DataFrame(cases)
    except Exception as e:
        st.warning(f"Could not parse Excel: {e}")
        return default_assets(), default_cases(default_assets())

# Load data
if uploaded:
    assets_df, cases_df = try_load_excel(uploaded)
else:
    assets_df = default_assets()
    cases_df = default_cases(assets_df)

st.subheader("Inputs — Assets")
assets_edit = st.data_editor(
    assets_df,
    column_order=["asset_id","asset_name"] + COMPONENT_COLS,
    disabled=["asset_id"],
    num_rows="dynamic",
    use_container_width=True
)

# Ensure every asset has exactly 3 cases
def ensure_three_cases(cases, assets):
    out = []
    for _, row in assets.iterrows():
        aid = int(row["asset_id"])
        subset = cases[cases["asset_id"] == aid]
        labels = ["Bear","Base","Bull"]
        needed = {l: {"prob": 0.0, "irr": 0.0} for l in labels}
        for _, r in subset.iterrows():
            needed[r["case_label"]] = {"prob": float(r["prob"]), "irr": float(r["irr"])}
        for l in labels:
            out.append({"asset_id": aid, "case_label": l, "prob": needed[l]["prob"], "irr": needed[l]["irr"]})
    return pd.DataFrame(out)

cases_df = ensure_three_cases(cases_df, assets_edit)

st.subheader("Inputs — Cases (per asset)")
cases_edit = st.data_editor(
    cases_df,
    column_order=["asset_id","case_label","prob","irr"],
    num_rows="dynamic",
    use_container_width=True
)

# Component weights (AC2..AM2)
default_w = {c: (0.1 if c in ["AC_ShortFlags","AF_BizModel","AG_TopDown","AH_Competition","AK_Custom1","AL_Custom2"] else
                 0.15 if c in ["AI_Industry"] else 0.05)
             for c in COMPONENT_COLS}
if show_weights:
    st.subheader("Component Weights (AC2..AM2)")
    w_df = pd.DataFrame([default_w])
    w_edit = st.data_editor(w_df, num_rows=1, use_container_width=True)
    weights = w_edit.iloc[0].to_dict()
else:
    weights = default_w

# Normalize case probabilities per asset (optional soft-normalize)
def normalize_probs(df):
    out = df.copy()
    for aid, grp in df.groupby("asset_id"):
        s = grp["prob"].sum()
        if s and abs(s-1.0) > 1e-6:
            out.loc[grp.index, "prob"] = grp["prob"] / s
    return out

cases_norm = normalize_probs(cases_edit)

# Run model
res = run_model(
    assets_df=assets_edit,
    cases_df=cases_norm,
    comp_weights=weights,
    top_n=top_n,
    min_pos=min_pos,
    max_pos=max_pos,
    k_offset=k_offset,
    normalize=normalize_final
)

st.subheader("Outputs — Weights")
st.dataframe(res[["asset_id","asset_name","J_PW_IRR","K_Confidence","Q_Blend","R_RankBlend","Weight","Weight_Norm"]].round(6),
             use_container_width=True)

st.bar_chart(res.set_index("asset_name")["Weight_Norm" if normalize_final else "Weight"])

# Download buttons
def to_excel_bytes(df):
    from pandas import ExcelWriter
    import xlsxwriter
    output = BytesIO()
    with ExcelWriter(output, engine="xlsxwriter") as writer:
        df.to_excel(writer, index=False, sheet_name="Portfolio")
    return output.getvalue()

csv_bytes = res.to_csv(index=False).encode("utf-8")
xl_bytes = to_excel_bytes(res)

st.download_button("Download results (CSV)", data=csv_bytes, file_name="portfolio_results.csv", mime="text/csv")
st.download_button("Download results (Excel)", data=xl_bytes, file_name="portfolio_results.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

st.caption("Tip: You can tweak Top-N / Min% / Max% / K2 on the left and edit tables above; results refresh automatically.")

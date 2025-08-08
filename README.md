
# Portfolio Sizer — No-Code Streamlit App (Replit-ready)

This app mirrors your Excel model for portfolio position sizing with three sections:
- **Inputs**: asset names, 3-case probabilities & IRRs, component scores (AC..AM)
- **Intermediates**: computed in the background (PW-IRR J, Confidence K, ranks, blended Q)
- **Outputs**: Optimal Position Size G (with Top-N, Min/Max%)

## How to run on Replit (no setup, no code)
1. Create a new **Python** repl.
2. Upload all files from this folder (or the ZIP) to Replit.
3. Make sure a `.replit` file exists with `streamlit run app.py ...` (already included).
4. Click **Run** — Streamlit UI will open.
5. Upload your Excel (optional) or edit directly in the tables.

## Parameters
- **Top-N** (G94): number of positions to size (others → 0%).
- **Min%/Max%** (F99/F98): position size bounds for Top-N.
- **K2 (offset)**: the confidence offset in your Excel (defaults to -40).

## Notes
- The app normalizes case probabilities per asset if they don’t sum to 1.
- You can optionally normalize final weights to sum to 100% (presentation choice).
- Export results to CSV/Excel. The app computes values (no external macros).

## Files
- `app.py` — Streamlit UI (no-code editing in tables)
- `calc.py` — minimal glue logic that mirrors your Excel formulas
- `requirements.txt` — dependencies
- `.replit` — start command for Replit

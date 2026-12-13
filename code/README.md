# Marketing Campaign Intelligence Agent

## Project Overview

This project was developed for the HackerRank Orchestrate December 2026 hackathon — Are the Campaigns Working?

The solution uses an AI-powered marketing analysis agent that combines campaign data, creative analysis, performance calculations and budget optimization to generate evidence-based marketing decisions.

## Key Features

- SQLite database retrieval and campaign brief analysis.
- Request-specific reporting cutoff validation.
- Image and video creative analysis.
- Primary and secondary performance metric calculations.
- Budget allocation based on eligibility and spending constraints.
- Fixed reservation and combined booking optimization.
- Pending outcome and secondary metric handling.
- A/B comparison analysis and controlled experiment recommendations.
- Automated response correction and local evaluation.
- Checkpoint-based execution and parallel processing.
- Agent traces and token usage reporting.

## Technology Stack

- Python
- Google Gemini API
- Gemini 3.1 Flash-Lite
- Gemini 3.5 Flash-Lite
- SQLite
- OpenCV
- Pillow
- NumPy
- Pandas

## Project Structure

| File | Purpose |
|---|---|
| agent.py | AI agent orchestration |
| data_loader.py | Campaign data retrieval |
| performance.py | Performance metric calculations |
| creative_analyzer.py | Image and video analysis |
| budget_optimizer.py | Budget allocation |
| booking_optimizer.py | Fixed booking optimization |
| bundle_optimizer.py | Combined booking optimization |
| prompts.py | Agent instructions and output schema |
| evaluator.py | Local response evaluation |
| bundle_evaluator.py | Combined booking evaluation |
| decision_corrector.py | Deterministic decision correction |
| metric_corrector.py | Metric reconciliation |
| response_corrector.py | Additional response validation and correction |
| main.py | Sequential execution |
| fast_main.py | Parallel execution |
| consolidate_results.py | Final result consolidation |
| generate_final_usage.py | Model-wise token usage reporting |
| requirements.txt | Python dependencies |
| evaluation/ | Evaluation reports and scored agent traces |

## Installation

Extract the solution files into the code directory of the original challenge repository. Keep the supplied dataset directory unchanged.

Create and activate a Python virtual environment.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r code/requirements.txt
```

Create a .env file in the repository root with the following configuration:

```text
GEMINI_API_KEY=YOUR_API_KEY
GEMINI_MODEL=gemini-3.5-flash-lite
```

API credentials are not included in the submission.

## Running the Agent

Run the following commands from the repository root.

### Sample execution

```powershell
python -X utf8 code/fast_main.py --sample --workers 2 --delay 5
```

### Scored execution

```powershell
python -X utf8 code/fast_main.py --workers 2 --delay 5
```

The execution supports checkpoint-based resumption. Existing completed requests are skipped.

### Final consolidation

```powershell
python -X utf8 code/consolidate_results.py
```

### Token usage reporting

```powershell
python -X utf8 code/generate_final_usage.py
```

## Output

The agent generates output.csv in the repository root using the required challenge output structure.

The output contains budget allocations, unallocated budget, decision metrics, creative recommendations, comparisons, evidence references and rationale.

## Evaluation Results

| Metric | Result |
|---|---:|
| Scored requests | 500 |
| Completed requests | 500 |
| Local evaluator PASS | 500 |
| Local evaluator FAIL | 0 |
| Local pass rate | 100% |
| Retained scored API calls | 500 |
| Recorded input tokens | 6,737,174 |
| Recorded output tokens | 500,376 |
| Total recorded tokens | 7,237,550 |

The evaluation results are based on the project's local evaluator and do not represent an official HackerRank score.

## Evaluation Artifacts

- evaluation/evaluation.md
- evaluation/usage_report.md
- evaluation/traces/

The scored traces preserve the original agent responses, retrieved evidence, final corrected responses and evaluation results.

## Limitations

- Actual API billing costs have not been independently verified.
- Recorded token totals may exclude earlier retries and development requests.
- Creative analysis uses sampled video frames rather than complete audio analysis.
- Model responses may vary across fresh executions.
- Local evaluation does not guarantee official challenge performance.

## Conclusion

The solution combines AI reasoning with deterministic calculations and validation to produce structured, evidence-based marketing campaign decisions while respecting reporting cutoffs, eligibility rules and budget constraints.
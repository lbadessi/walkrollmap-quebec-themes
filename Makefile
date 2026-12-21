# One command per step. On Windows without make, run the python line directly,
# e.g.  .venv\Scripts\python -m src.step1_download
PY ?= .venv/Scripts/python

.PHONY: site step1 step2 step3 step4 label review step4-summary step5 step6 step7

site:
	$(PY) -m src.site_builder

step1:
	$(PY) -m src.step1_download
	$(PY) -m src.step1_summary
	$(PY) -m src.site_builder

step2:
	$(PY) -m src.step2_clean
	$(PY) -m src.site_builder

step3:
	$(PY) -m src.step3_codebook_check
	$(PY) -m src.site_builder

step4:
	$(PY) -m src.step4_sample
	$(PY) -m src.step4_summary
	$(PY) -m src.site_builder

# Open http://127.0.0.1:8765 after starting it; Ctrl+C to stop.
label:
	$(PY) -m src.step4_label_tool

review:
	$(PY) -m src.step4_review

step4-summary:
	$(PY) -m src.step4_summary
	$(PY) -m src.site_builder

# L4 labels come from Claude Code helper agents (see src/step5_agent.py): run
# "step5_agent prep", have the agents write cache/agent_llm/gold/out_XX.jsonl, then make step5.
step5:
	$(PY) -m src.step5_baselines
	$(PY) -m src.step5_agent collect
	$(PY) -m src.step5_combine
	$(PY) -m src.step5_evaluate
	$(PY) -m src.step5_error_tags
	$(PY) -m src.step5_summary
	$(PY) -m src.site_builder
	$(PY) -m src.site_builder

# step6 labelling: `$(PY) -m src.step5_agent prep --ids all --run all`, then helper agents with
# docs/agent_prompt_fr.md write cache/agent_llm/all/out_XX.jsonl (manual, not in make).
step6:
	$(PY) -m src.step5_agent collect --run all --name L4_claude_all
	$(PY) -m src.step6_streets
	$(PY) -m src.step6_apply
	$(PY) -m src.site_builder

step7:
	$(PY) -m src.step7_note
	$(PY) -m src.site_builder

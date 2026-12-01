#!/bin/bash
main() {
cd ~/projects/gurdy3
O=$1; mkdir -p $O
export PYTHONPATH=gurdy_core OLLAMA_URL=http://127.0.0.1:11437
P="nice -n 19 $HOME/projects/.venv-gurdy3/bin/python"
F15="--fix stop_goal --fix vocab_phrases --fix via_first --fix strict_handoff --fix avoid_by_code"
RF="$F15 --fix route_final"
M=gurdy-sft-400
echo "start $(date -u +%T)"
# DEV 46 (planner only)
$P -m brain.eval.vln_dev --keyword --out $O/dev_kw_before.json > $O/dev_kw_before.log 2>&1
$P -m brain.eval.vln_dev --keyword $F15 --out $O/dev_kw_after.json > $O/dev_kw_after.log 2>&1
$P -m brain.eval.vln_dev --mock --keyword --out $O/dev_mock_kw_before.json > $O/dev_mock_kw_before.log 2>&1
$P -m brain.eval.vln_dev --mock --keyword $F15 --out $O/dev_mock_kw_after.json > $O/dev_mock_kw_after.log 2>&1
for fb in "" "--no-fallback"; do t=${fb:+_alone}
  $P -m brain.eval.vln_dev --model $M --repair-final-pass $fb --out $O/dev_m${t}_before.json > $O/dev_m${t}_before.log 2>&1
  $P -m brain.eval.vln_dev --model $M --repair-final-pass $fb $F15 --out $O/dev_m${t}_after.json > $O/dev_m${t}_after.log 2>&1
  $P -m brain.eval.vln_dev --model $M --repair-final-pass $fb $RF --out $O/dev_m${t}_after_rf.json > $O/dev_m${t}_after_rf.log 2>&1
  echo "dev model$t done $(date -u +%T)"
done
# regression 22 + DEV Gazebo episodes 3 (agent + mock, Gazebo scorer)
for suite in vln_regression_v1 vln_episodes_dev; do
  $P -m brain.eval.vln_offline_suite brain/eval/$suite.yaml --repair-final-pass --model $M --out $O/${suite}_m_before.json > $O/${suite}_m_before.log 2>&1
  $P -m brain.eval.vln_offline_suite brain/eval/$suite.yaml --repair-final-pass --model $M $F15 --codes-from-verdicts --out $O/${suite}_m_after.json > $O/${suite}_m_after.log 2>&1
  $P -m brain.eval.vln_offline_suite brain/eval/$suite.yaml --repair-final-pass --model $M $RF --codes-from-verdicts --out $O/${suite}_m_after_rf.json > $O/${suite}_m_after_rf.log 2>&1
  $P -m brain.eval.vln_offline_suite brain/eval/$suite.yaml --repair-final-pass --out $O/${suite}_kw_before.json > $O/${suite}_kw_before.log 2>&1
  $P -m brain.eval.vln_offline_suite brain/eval/$suite.yaml --repair-final-pass $F15 --codes-from-verdicts --out $O/${suite}_kw_after.json > $O/${suite}_kw_after.log 2>&1
  echo "$suite done $(date -u +%T)"
done
echo "DONE $(date -u +%T)"
}
main "$@"

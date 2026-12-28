#!/bin/bash
cd "$(dirname "$0")" || exit 1
if [ -x ".venv/bin/python3" ]; then
  .venv/bin/python3 scripts/push_oa_draft.py
else
  python3 scripts/push_oa_draft.py
fi
echo ""
read -n 1 -s -r -p "按任意键关闭窗口..."
echo ""

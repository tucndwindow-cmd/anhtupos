from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
text=(ROOT/'ui/ui_polish.py').read_text(encoding='utf-8')
required=[
'MODULE70_DIALOG_FORM_SYSTEM','QTimer.singleShot','QFormLayout.ExpandingFieldsGrow',
'QFormLayout.WrapLongRows','def _button_role','def _normalize_dialog_layouts',
'btn.setMinimumSize(104, 40)'
]
missing=[item for item in required if item not in text]
if missing:
    raise SystemExit('DIALOG FORM SYSTEM CHECK FAILED: '+', '.join(missing))
print('=== DIALOG FORM SYSTEM STATIC CHECK PASS - Module74 ===')

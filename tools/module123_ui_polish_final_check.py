from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
ui=(ROOT/'ui/ui_polish.py').read_text(encoding='utf-8')
modern=(ROOT/'ui/modern_components.py').read_text(encoding='utf-8')
app=(ROOT/'core/app.py').read_text(encoding='utf-8')
for token in ['GlobalUiPolishFilter','polish_action_table','polish_dialog_geometry','install_global_ui_polish','_natural_action_width']:
    assert token in ui, token
for token in ['_resize_action_column_to_contents','ScrollPerPixel','max(160, action_width)']:
    assert token in modern, token
assert 'install_global_ui_polish(app)' in app
print('=== MODULE123 UI POLISH FINAL CHECK PASS ===')

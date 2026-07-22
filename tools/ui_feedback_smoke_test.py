from pathlib import Path
import ast

ROOT = Path(__file__).resolve().parents[1]


def main():
    feedback_path = ROOT / 'ui' / 'feedback.py'
    style_path = ROOT / 'theme' / 'style.py'
    main_window_path = ROOT / 'ui' / 'main_window.py'

    feedback_source = feedback_path.read_text(encoding='utf-8')
    style_source = style_path.read_text(encoding='utf-8')
    main_source = main_window_path.read_text(encoding='utf-8')

    tree = ast.parse(feedback_source)
    classes = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
    functions = {node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}

    required_classes = {'Toast', 'ToastManager', 'ConfirmDialog', 'LoadingOverlay'}
    missing_classes = sorted(required_classes - classes)
    if missing_classes:
        raise AssertionError(f'Missing UI classes: {missing_classes}')
    if 'busy_overlay' not in functions:
        raise AssertionError('Missing busy_overlay context manager')

    for token in ('premiumToast', 'loadingOverlay', 'premiumConfirmDialog'):
        if token not in style_source:
            raise AssertionError(f'Missing theme token: {token}')
    for token in ('ToastManager', 'def notify(', 'toast_manager.reposition()'):
        if token not in main_source:
            raise AssertionError(f'MainWindow integration missing: {token}')

    print('UI_FEEDBACK_SMOKE_PASS')


if __name__ == '__main__':
    main()

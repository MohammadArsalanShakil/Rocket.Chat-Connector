"""Desktop approvals/file selection on macOS and Linux. No headless approval bypass."""
import argparse
import sys

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=['approve', 'pick'], required=True)
    args = parser.parse_args()
    import tkinter as tk
    from tkinter import filedialog, scrolledtext
    root = tk.Tk()
    root.title('Approve Rocket.Chat action')
    result = ''
    def finish(value=''):
        nonlocal result
        result = value
        root.destroy()
    root.protocol('WM_DELETE_WINDOW', finish)
    root.bind('<Escape>', lambda _: finish())
    root.after(90000, finish)
    if args.mode == 'pick':
        root.withdraw()
        result = filedialog.askopenfilename(parent=root, title='Choose a file to upload to Rocket.Chat')
        root.destroy()
    else:
        details = sys.stdin.read()
        root.geometry('760x580')
        tk.Label(root, text='Review the exact action. Nothing changes until you approve.').pack(padx=15, pady=12)
        box = scrolledtext.ScrolledText(root, wrap=tk.NONE)
        box.pack(fill=tk.BOTH, expand=True, padx=15)
        box.insert('1.0', details)
        box.configure(state=tk.DISABLED)
        buttons = tk.Frame(root)
        buttons.pack(pady=12)
        tk.Button(buttons, text='Approve', command=lambda: finish('APPROVED')).pack(side=tk.LEFT, padx=10)
        cancel = tk.Button(buttons, text='Cancel', command=finish)
        cancel.pack(side=tk.LEFT, padx=10)
        cancel.focus_set()
        root.bind('<Return>', lambda _: finish())
        root.mainloop()
    sys.stdout.write(result)

if __name__ == '__main__':
    try:
        main()
    except Exception:
        print('Desktop dialog unavailable. Install Tk and run in an interactive desktop session.', file=sys.stderr)
        sys.exit(1)

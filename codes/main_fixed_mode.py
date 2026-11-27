"""
main_fixed_mode.py  -  Entry point for the uniform policies (kept for the
earlier command form)

The uniform policies are run by main.py with --policy fm0, fm1 or fm2. This
file accepts the earlier form with --mode and passes it on:

  python main_fixed_mode.py base 10 --seed 1 --di HD --mode 2
is the same as
  python main.py base 10 --seed 1 --di HD --policy fm2
"""

import sys

import main as entry


def main():
    argv = sys.argv[1:]
    if '--mode' not in argv:
        sys.exit("main_fixed_mode.py needs --mode 0, 1 or 2")
    position = argv.index('--mode')
    mode = argv[position + 1]
    if mode not in ('0', '1', '2'):
        sys.exit("--mode must be 0, 1 or 2")
    argv = argv[:position] + argv[position + 2:] + ['--policy', f"fm{mode}"]
    entry.main(argv)


if __name__ == "__main__":
    main()

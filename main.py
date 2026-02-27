import argparse

from alter_ego.app import launch_app


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Alter Ego app.")
    parser.add_argument(
        "--rebuild-index",
        action="store_true",
        help="Rebuild vector_store from files in Sources/ before launch.",
    )
    args = parser.parse_args()
    launch_app(rebuild_index=args.rebuild_index)


if __name__ == "__main__":
    main()

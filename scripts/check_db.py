"""Check the travel planner Postgres connection."""

from db.connection import close_pool, ping, setup_checkpointer


def main() -> None:
    info = ping()
    print("Connected to Postgres")
    print(f"  database: {info['database']}")
    print(f"  user:     {info['user']}")
    print(f"  version:  {info['version']}")

    setup_checkpointer()
    print("LangGraph checkpoint tables are ready")
    close_pool()


if __name__ == "__main__":
    main()

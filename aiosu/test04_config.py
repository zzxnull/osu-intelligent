from pathlib import Path
import copy

from agent_config.agent_config import (
    load_agent_config,
    validate_agent_config
)


ROOT_DIR = Path(__file__).resolve().parent

CONFIG_PATH = (
    ROOT_DIR
    / "agents"
    / "configs"
    / "default.json"
)


def main():
    print("Loading agent configuration...\n")

    # Test loading
    config = load_agent_config(CONFIG_PATH)

    print("[OK] Configuration loaded.")
    print(f"Agent: {config['name']}")
    print(f"Version: {config['version']}")

    # Display movement settings
    print("\nMovement:")

    for name, value in config["movement"].items():
        print(f"  {name}: {value}")

    # Display tapping settings
    print("\nTapping:")

    for name, value in config["tapping"].items():
        print(f"  {name}: {value}")

    # Test validation
    print("\nTesting validation...")

    validate_agent_config(config)
    print("[OK] Valid configuration accepted.")

    # Deliberately introduce an invalid value
    invalid_config = copy.deepcopy(config)
    invalid_config["movement"]["cursor_activity"] = 5.0

    try:
        validate_agent_config(invalid_config)
        print("[ERROR] Invalid configuration was accepted!")

    except ValueError as error:
        print(f"[OK] Invalid configuration rejected: {error}")

    print("\nAll tests completed.")


if __name__ == "__main__":
    main()
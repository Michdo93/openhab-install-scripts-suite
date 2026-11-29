"""Generic setup example for the digitalstrom openHAB binding."""
from openhab_install_scripts_suite.binding_examples import run_binding_example

BINDING = "digitalstrom"


def run(client) -> None:
    run_binding_example(client, BINDING)


if __name__ == "__main__":
    from openhab_install_scripts_suite.cli import main
    main()

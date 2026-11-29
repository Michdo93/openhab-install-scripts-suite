"""Generic setup example for the amazonechocontrol openHAB binding."""
from openhab_install_scripts_suite.binding_examples import run_binding_example

BINDING = "amazonechocontrol"


def run(client) -> None:
    run_binding_example(client, BINDING)


if __name__ == "__main__":
    from openhab_install_scripts_suite.cli import main
    main()

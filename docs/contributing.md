# Contributing binding examples

Give each binding its own `bindings/<id>/` directory and standalone `install.py`. Put shared authentication, file generation, and verification reporting in `src/openhab_install_scripts_suite/` so contributors can reuse them.

## Document the workflow

1. Verify the add-on ID and skip installation idempotently if it is already installed.
2. Start discovery for this binding if it supports scanning. Then limit Inbox results to this binding.
3. Clearly report manual steps and unsupported discovery.
4. Approve Inbox entries only after confirmation.
5. Read the Thing configuration and channels from a real Thing. Do not assume example channel UIDs are universally valid.
6. Generate `<binding>.things`, `<binding>.items`, and `<binding>.sitemap` with the Jinja templates. Clearly mark unknown device-specific values as placeholders.
7. Use `openhab-test-suite` to check at least the existence and reachability of expected Things and Items. Check Rules only if the example creates them. Commands to actuators require a separate, explicit confirmation.

## Pull requests

Describe the openHAB version, tested binding version, required hardware, manual steps, and known limitations. Never commit tokens, passwords, private URLs, or customer data. Changes to `generated/` do not belong in the pull request.

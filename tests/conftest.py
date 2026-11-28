import os

# Qt must use a headless platform plugin when running in CI / test environments.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

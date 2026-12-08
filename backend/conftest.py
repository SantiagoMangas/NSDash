import os

# Contraseña solo para pytest. No es un secreto de producción.
TEST_ADMIN_PASSWORD = "1234"

os.environ["ADMIN_INITIAL_PASSWORD"] = TEST_ADMIN_PASSWORD

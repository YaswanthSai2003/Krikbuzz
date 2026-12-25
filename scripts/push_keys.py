"""Create an untracked local VAPID key, printing only the public half."""

from base64 import urlsafe_b64encode
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

path = Path("data/vapid.pem")
path.parent.mkdir(exist_ok=True)
if path.exists():
    key = serialization.load_pem_private_key(path.read_bytes(), password=None)
else:
    key = ec.generate_private_key(ec.SECP256R1())
    with path.open("xb") as out:
        path.chmod(0o600)
        out.write(
            key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )
public = key.public_key().public_bytes(
    serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
)
print("VAPID_PUBLIC_KEY=" + urlsafe_b64encode(public).decode().rstrip("="))
print("VAPID_PRIVATE_FILE=data/vapid.pem")

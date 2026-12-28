"""Certificado TLS autofirmado del anfitrión. La confianza NO viene del
certificado sino de la huella, que se fija en el emparejamiento."""
import datetime
import hashlib
import os
import ssl

from cryptography import x509
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID


def crear_si_falta(carpeta: str):
    cert_p, key_p = os.path.join(carpeta, "tls.crt"), os.path.join(carpeta, "tls.key")
    if not (os.path.exists(cert_p) and os.path.exists(key_p)):
        os.makedirs(carpeta, exist_ok=True)
        clave = ec.generate_private_key(ec.SECP256R1(), default_backend())
        nombre = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, u"atrium")])
        cert = (x509.CertificateBuilder().subject_name(nombre).issuer_name(nombre)
                .public_key(clave.public_key()).serial_number(x509.random_serial_number())
                # fechas fijas y amplias: muchos equipos viejos tienen el reloj mal
                .not_valid_before(datetime.datetime(2000, 1, 1))
                .not_valid_after(datetime.datetime(2049, 1, 1))
                .sign(clave, hashes.SHA256(), default_backend()))
        with open(key_p, "wb") as f:
            f.write(clave.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                        serialization.NoEncryption()))
        with open(cert_p, "wb") as f:
            f.write(cert.public_bytes(serialization.Encoding.PEM))
    return cert_p, key_p


def contexto_servidor(cert_p, key_p) -> ssl.SSLContext:
    c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    c.options |= ssl.OP_NO_TLSv1 | ssl.OP_NO_TLSv1_1
    c.load_cert_chain(cert_p, key_p)
    return c


def contexto_cliente() -> ssl.SSLContext:
    c = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    c.options |= ssl.OP_NO_TLSv1 | ssl.OP_NO_TLSv1_1
    c.check_hostname = False
    c.verify_mode = ssl.CERT_NONE  # se compara la huella justo después de conectar
    return c


def huella(der: bytes) -> bytes:
    return hashlib.sha256(der).digest()

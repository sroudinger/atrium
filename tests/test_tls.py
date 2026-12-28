import asyncio
import ssl

from atrium.nucleo import certificado


def test_tls_y_huella(tmp_path):
    cert, key = certificado.crear_si_falta(str(tmp_path))
    with open(cert) as f:
        esperada = certificado.huella(ssl.PEM_cert_to_DER_cert(f.read()))

    async def principal():
        async def atender(r, w):
            w.write(await r.readexactly(4))
            await w.drain()
            w.close()

        srv = await asyncio.start_server(atender, "127.0.0.1", 0, ssl=certificado.contexto_servidor(cert, key))
        puerto = srv.sockets[0].getsockname()[1]
        r, w = await asyncio.open_connection("127.0.0.1", puerto, ssl=certificado.contexto_cliente())
        der = w.get_extra_info("ssl_object").getpeercert(binary_form=True)
        w.write(b"hola")
        assert await r.readexactly(4) == b"hola"
        w.close()
        srv.close()
        await srv.wait_closed()
        assert certificado.huella(der) == esperada

    loop = asyncio.SelectorEventLoop()
    try:
        loop.run_until_complete(principal())
    finally:
        loop.close()

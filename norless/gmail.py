import os
import sys
import json

from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs
import threading

from urllib.request import OpenerDirector, HTTPSHandler
from urllib.parse import urlencode
from typing import TypedDict

AUTH_ENDPOINT = 'https://accounts.google.com/o/oauth2/v2/auth'
TOKEN_ENDPOINT = 'https://www.googleapis.com/oauth2/v4/token'
SCOPE = 'https://mail.google.com'

opener = OpenerDirector()
opener.add_handler(HTTPSHandler())


def gen_auth_url(client_id: str, redirect_uri: str) -> str:
    params = {
        'client_id': client_id,
        'redirect_uri': redirect_uri,
        'scope': SCOPE,
        'access_type': 'offline',
        'response_type': 'code',
    }

    return '{}?{}'.format(AUTH_ENDPOINT, urlencode(params))


def get_tokens(client_id: str, secret: str, code: str, redirect_uri: str) -> dict[str, object]:
    params = {
        'client_id': client_id,
        'client_secret': secret,
        'code': code,
        'redirect_uri': redirect_uri,
        'grant_type': 'authorization_code',
    }

    response = opener.open(TOKEN_ENDPOINT, urlencode(params).encode()).read()
    return json.loads(response)  # type: ignore[no-any-return]


class TokenDict(TypedDict):
    access_token: str
    expires_in: int


def refresh_token(client_id: str, secret: str, refresh_token: str) -> TokenDict:
    params = {}
    params['client_id'] = client_id
    params['client_secret'] = secret
    params['refresh_token'] = refresh_token
    params['grant_type'] = 'refresh_token'

    response = opener.open(TOKEN_ENDPOINT, urlencode(params).encode())
    if response.code == 200:
        return json.loads(response.read())  # type: ignore[no-any-return]
    raise Exception('Refresh error {}'.format(response.read()))


class OAuthCallbackHandler(BaseHTTPRequestHandler):
    authorization_code = None

    def do_GET(self) -> None:
        query = parse_qs(urlparse(self.path).query)

        if 'code' in query:
            OAuthCallbackHandler.authorization_code = query['code'][0]

            self.send_response(200)
            self.send_header('Content-Type', 'text/html')
            self.end_headers()
            self.wfile.write(b"""
                <html>
                <body>
                    <h2>Authentication complete.</h2>
                    You may close this window.
                </body>
                </html>
            """)

            # Shut down after handling the callback
            threading.Thread(target=self.server.shutdown, daemon=True).start()

        else:
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b'Missing authorization code.')

    def log_message(self, format, *args):  # type: ignore[no-untyped-def]
        # Silence logging
        pass


def main() -> None:
    from norless.config import NorlessConfig

    config_path = os.path.expanduser('~/.config/norless.toml')
    cfg = NorlessConfig(config_path)

    if sys.argv[1] == 'login':
        from_email = sys.argv[2]
        xoauth = cfg.smtp_accounts[from_email].xoauth2
        assert xoauth

        server = HTTPServer(('127.0.0.1', 0), OAuthCallbackHandler)

        host, port, *_ = server.server_address
        redirect_uri = f'http://127.0.0.1:{port}/'
        login_url = gen_auth_url(xoauth.client_id, redirect_uri)
        print('Login URI:', login_url)
        print('Waiting for callback...')
        server.serve_forever()
        assert OAuthCallbackHandler.authorization_code
        print(
            get_tokens(
                xoauth.client_id,
                xoauth.secret,
                OAuthCallbackHandler.authorization_code,
                redirect_uri,
            )
        )


if __name__ == '__main__':
    main()

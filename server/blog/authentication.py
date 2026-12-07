from django.utils.translation import gettext_lazy as _
from rest_framework import exceptions
from rest_framework.authentication import TokenAuthentication, get_authorization_header


class JWTKeywordTokenAuthentication(TokenAuthentication):
    """DRF 토큰(보안키) 인증. 두 가지 헤더 형식을 모두 받는다.

    - ``Authorization: JWT <token>``   : ch03/ch08 강의 자료 (Edge, curl)
    - ``Authorization: Token <token>`` : ch05 강의 자료 (Android CloadImage)

    토큰은 /api-token-auth/ 또는 ``manage.py drf_create_token <user>`` 로 발급한다.
    (실제 JSON Web Token 이 아니라 DRF authtoken 의 키워드만 바꾼 것)
    """
    keyword = 'JWT'
    keywords = ('JWT', 'Token')

    def authenticate(self, request):
        auth = get_authorization_header(request).split()
        accepted = {k.lower().encode() for k in self.keywords}
        if not auth or auth[0].lower() not in accepted:
            return None
        if len(auth) == 1:
            raise exceptions.AuthenticationFailed(_('Invalid token header. No credentials provided.'))
        if len(auth) > 2:
            raise exceptions.AuthenticationFailed(_('Invalid token header. Token string should not contain spaces.'))
        try:
            token = auth[1].decode()
        except UnicodeError:
            raise exceptions.AuthenticationFailed(
                _('Invalid token header. Token string should not contain invalid characters.'))
        return self.authenticate_credentials(token)

from rest_framework.authentication import TokenAuthentication


class JWTKeywordTokenAuthentication(TokenAuthentication):
    """DRF 토큰 인증을 강의 자료와 같은 헤더 형식으로 받는다.

    Authorization: JWT <drf_create_token 으로 발급한 토큰>
    (실제 JSON Web Token 이 아니라 DRF authtoken 의 키워드만 'JWT' 로 바꾼 것)
    """
    keyword = 'JWT'

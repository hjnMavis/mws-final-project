"""게시글 쓰기 권한.

- 조회(GET/HEAD/OPTIONS)는 기존 규칙을 따른다.
- 'readonly' 그룹 사용자(채점·조회용 계정)는 작성·수정·삭제할 수 없다.
- 수정·삭제는 글쓴이 본인 또는 관리자(staff)만 할 수 있다.
"""
from rest_framework import permissions

READONLY_GROUP = 'readonly'


def is_readonly_user(user):
    return user.is_authenticated and user.groups.filter(name=READONLY_GROUP).exists()


def can_change_post(user, post):
    return user.is_authenticated and not is_readonly_user(user) and (
        user.is_staff or post.author_id == user.id)


class CanWritePost(permissions.BasePermission):
    message = '조회용 계정은 게시글을 작성·수정·삭제할 수 없습니다.'

    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        return request.user.is_authenticated and not is_readonly_user(request.user)

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return can_change_post(request.user, obj)

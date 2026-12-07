"""Final project: 이미지 목록·획득 REST API (/api/...).

- 2-4 (기본): GET /api/images/            페이지 단위 목록
              GET /api/images/<id>/       게시물 1건
              GET /api/images/<id>/image/ 이미지 파일(바이너리)
- F2 (자유): 목록 필터(label, date_from, date_to, q, min_count, since_id, source)
             GET /api/images/stats/        객체별·날짜별 건수 요약
- 보조:      GET /api/me/                   토큰 확인 (앱 로그인 검증용)

모두 토큰(Authorization: Token|JWT <key>) 또는 세션 로그인이 필요하다.
"""
import datetime
import mimetypes

from django.db.models import Count, Max
from django.db.models.functions import TruncDate
from django.http import FileResponse, Http404
from django.utils import timezone
from rest_framework import permissions, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from .models import Post
from .serializers import ImageSerializer


class ImagePagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 100


def _parse_date(value, name):
    try:
        return datetime.date.fromisoformat(value)
    except ValueError:
        raise ValidationError({name: 'YYYY-MM-DD 형식이어야 합니다.'})


def _parse_int(value, name, minimum=0):
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise ValidationError({name: '정수여야 합니다.'})
    if n < minimum:
        raise ValidationError({name: f'{minimum} 이상이어야 합니다.'})
    return n


def filter_posts(qs, params):
    """F2: 쿼리 파라미터로 게시물을 거른다. 잘못된 값은 400 으로 돌려준다."""
    label = params.get('label')
    if label:
        labels = [x.strip() for x in label.split(',') if x.strip()]
        qs = qs.filter(label__in=labels)
    q = params.get('q')
    if q:
        from django.db.models import Q
        qs = qs.filter(Q(title__icontains=q) | Q(text__icontains=q))
    tz = timezone.get_current_timezone()
    if params.get('date_from'):
        d = _parse_date(params['date_from'], 'date_from')
        qs = qs.filter(created_date__gte=datetime.datetime.combine(d, datetime.time.min, tzinfo=tz))
    if params.get('date_to'):
        d = _parse_date(params['date_to'], 'date_to')
        qs = qs.filter(created_date__lt=datetime.datetime.combine(d + datetime.timedelta(days=1),
                                                                  datetime.time.min, tzinfo=tz))
    if params.get('min_count'):
        qs = qs.filter(count__gte=_parse_int(params['min_count'], 'min_count'))
    if params.get('since_id'):
        qs = qs.filter(pk__gt=_parse_int(params['since_id'], 'since_id'))
    if params.get('source'):
        qs = qs.filter(source=params['source'])
    return qs


ORDERINGS = {'-created_date': ('-created_date', '-pk'), 'created_date': ('created_date', 'pk'),
             '-id': ('-pk',), 'id': ('pk',)}


class ImageViewSet(viewsets.ReadOnlyModelViewSet):
    """GET /api/images/ (목록), /api/images/<id>/ (1건), /api/images/<id>/image/ (파일), /api/images/stats/"""
    serializer_class = ImageSerializer
    pagination_class = ImagePagination
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = Post.objects.select_related('author')
        if self.action in ('list', 'stats'):
            qs = filter_posts(qs, self.request.query_params)
            ordering = self.request.query_params.get('ordering', '-created_date')
            if ordering not in ORDERINGS:
                raise ValidationError({'ordering': f'{", ".join(ORDERINGS)} 중 하나'})
            qs = qs.order_by(*ORDERINGS[ordering])
        return qs

    @action(detail=True, methods=['get'])
    def image(self, request, pk=None):
        post = self.get_object()
        if not post.image:
            raise Http404('이미지가 없습니다.')
        try:
            fh = post.image.open('rb')
        except (FileNotFoundError, OSError):
            raise Http404('이미지 파일을 찾을 수 없습니다.')
        ctype = mimetypes.guess_type(post.image.name)[0] or 'application/octet-stream'
        return FileResponse(fh, content_type=ctype)

    @action(detail=False, methods=['get'])
    def stats(self, request):
        qs = self.get_queryset().order_by()
        agg = qs.aggregate(total=Count('pk'), latest_id=Max('pk'), latest=Max('created_date'))
        by_label = (qs.exclude(label='').values('label').annotate(posts=Count('pk'))
                    .order_by('-posts', 'label'))
        tz = timezone.get_current_timezone()
        by_day = (qs.annotate(day=TruncDate('created_date', tzinfo=tz)).values('day')
                  .annotate(posts=Count('pk')).order_by('-day')[:14])
        return Response({
            'total': agg['total'],
            'latest_id': agg['latest_id'],
            'latest_created_date': agg['latest'],
            'by_label': [{'label': r['label'], 'count': r['posts']} for r in by_label],
            'by_day': [{'date': r['day'].isoformat(), 'count': r['posts']} for r in by_day],
        })


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def me(request):
    """토큰이 유효한지 확인한다. 앱 로그인 화면에서 사용."""
    u = request.user
    return Response({'id': u.pk, 'username': u.username, 'is_staff': u.is_staff})

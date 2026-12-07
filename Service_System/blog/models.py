from django.conf import settings
from django.db import models
from django.utils import timezone


class Post(models.Model):
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    text = models.TextField()
    created_date = models.DateTimeField(default=timezone.now)
    published_date = models.DateTimeField(blank=True, null=True)
    image = models.ImageField(upload_to='blog_image/%Y/%m/%d/', default='blog_image/default_error.png')

    # ---- Edge(YOLO) 검출 메타데이터 (F2: 객체별 검색·통계) ----
    # 사람이 직접 쓴 글은 비워 둔다. Edge 는 /api_root/Post/ 로 함께 보낸다.
    label = models.CharField(max_length=50, blank=True, default='', db_index=True,
                             help_text='검출된 객체 클래스 이름 (COCO, 예: person)')
    count = models.PositiveIntegerField(default=0, help_text='프레임 안의 해당 객체 수')
    confidence = models.FloatField(null=True, blank=True, help_text='가장 높은 검출 신뢰도 0~1')
    source = models.CharField(max_length=100, blank=True, default='',
                              help_text='게시한 Edge 장치 이름')

    class Meta:
        indexes = [models.Index(fields=['-created_date'])]

    def publish(self):
        self.published_date = timezone.now()
        self.save()

    def __str__(self):
        return self.title

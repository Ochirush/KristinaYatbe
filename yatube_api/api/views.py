# TODO:  Напишите свой вариант

from rest_framework import viewsets, permissions, filters
from posts.models import Post, Follow, Comment, User, Group
from .serializers import (
    PostSerializer,
    FollowSerializer,
    CommentSerializer,
    GroupSerializer)
from rest_framework.exceptions import ValidationError
from .permissions import IsAuthorOrReadOnlyPermission
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.exceptions import NotFound, NotAuthenticated
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.response import Response
# from rest_framework import status


class FollowViewSet(viewsets.ModelViewSet):
    serializer_class = FollowSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [filters.SearchFilter]
    search_fields = ['following__username']

    def get_queryset(self):
        return Follow.objects.filter(user=self.request.user)

    # подписка
    def perform_create(self, serializer):
        following = serializer.validated_data.get('following')
        if not User.objects.filter(id=following.id).exists():
            raise ValidationError(
                {"detail": "Пользователь не найден."}
            )

        # самоподписка минус вайб
        if following == self.request.user:
            raise ValidationError(
                {"detail": "Нельзя подписаться на самого себя."}
            )

        # двойная подписка минус вайб
        if Follow.objects.filter(user=self.request.user,
                                 following=following).exists():
            raise ValidationError(
                {"detail": "Вы уже подписаны на этого пользователя."}
            )

        serializer.save(user=self.request.user)


class PostLimitOffsetPagination(LimitOffsetPagination):
    default_limit = 10
    max_limit = 50


class PostViewSet(viewsets.ModelViewSet):
    queryset = Post.objects.all()
    serializer_class = PostSerializer
    permission_classes = [IsAuthorOrReadOnlyPermission]
    filter_backends = [filters.SearchFilter]
    search_fields = ['^text']
    pagination_class = PostLimitOffsetPagination

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)

    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            return [AllowAny()]
        return [IsAuthenticated(), IsAuthorOrReadOnlyPermission()]

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())

        # Если указаны limit/offset, возвращаем словарь с пагинацией
        if 'limit' in request.query_params or 'offset' in request.query_params:
            page = self.paginate_queryset(queryset)
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                return self.get_paginated_response(serializer.data)

        # Иначе просто список постов (чтобы тест проходил)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)


class CommentViewSet(viewsets.ModelViewSet):
    serializer_class = CommentSerializer
    permission_classes = [IsAuthorOrReadOnlyPermission]

    def get_queryset(self):
        post_id = self.kwargs.get('post_pk')
        try:
            post = Post.objects.get(pk=post_id)
        except Post.DoesNotExist:
            raise NotFound("Post not found")
        return Comment.objects.filter(post=post)

    def perform_create(self, serializer):
        if not self.request.user.is_authenticated:
            raise NotAuthenticated("Нужно зарегаться")

        post_id = self.kwargs.get('post_pk')
        try:
            post = Post.objects.get(pk=post_id)
        except Post.DoesNotExist:
            raise NotFound("Post not found")
        serializer.save(post=post, author=self.request.user)


class GroupViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Group.objects.all()
    serializer_class = GroupSerializer

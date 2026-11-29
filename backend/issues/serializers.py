from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.contrib.gis.geos import Point
from rest_framework import serializers

from .models import Issue, StatusUpdate

User = get_user_model()
MAX_PHOTO_BYTES = 5 * 1024 * 1024


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "username", "email", "is_staff"]


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = ["username", "email", "password"]
        extra_kwargs = {"email": {"required": True}}

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value.lower()

    def validate(self, attrs):
        validate_password(attrs["password"], User(username=attrs.get("username", ""), email=attrs.get("email", "")))
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class StatusUpdateSerializer(serializers.ModelSerializer):
    by = serializers.CharField(source="author.username", read_only=True, default="System")

    class Meta:
        model = StatusUpdate
        fields = ["status", "note", "by", "created_at"]


class IssueSerializer(serializers.ModelSerializer):
    latitude = serializers.FloatField(write_only=True, min_value=-90, max_value=90)
    longitude = serializers.FloatField(write_only=True, min_value=-180, max_value=180)
    lat = serializers.SerializerMethodField()
    lng = serializers.SerializerMethodField()
    reporter_name = serializers.CharField(source="reporter.username", read_only=True)
    support_count = serializers.SerializerMethodField()
    supported = serializers.SerializerMethodField()
    updates = StatusUpdateSerializer(many=True, read_only=True)
    distance = serializers.SerializerMethodField()

    class Meta:
        model = Issue
        fields = ["id", "category", "title", "description", "address", "photo", "status",
                  "latitude", "longitude", "lat", "lng", "reporter_name", "support_count",
                  "supported", "updates", "distance", "created_at", "resolved_at"]
        read_only_fields = ["status", "created_at", "resolved_at"]

    def get_lat(self, obj):
        return obj.location.y

    def get_lng(self, obj):
        return obj.location.x

    def get_distance(self, obj):
        d = getattr(obj, "distance", None)  # only set on duplicate-check results
        return round(d.m) if d is not None else None

    def get_support_count(self, obj):
        return len(obj.upvotes.all())

    def get_supported(self, obj):
        user = getattr(self.context.get("request"), "user", None)
        return bool(user and user.is_authenticated and any(u.id == user.id for u in obj.upvotes.all()))

    def validate_title(self, value):
        value = value.strip()
        if len(value) < 5:
            raise serializers.ValidationError("Title must be at least 5 characters.")
        return value

    def validate_description(self, value):
        value = value.strip()
        if len(value) < 10:
            raise serializers.ValidationError("Describe the problem in at least 10 characters.")
        return value

    def validate_photo(self, photo):
        if photo and photo.size > MAX_PHOTO_BYTES:
            raise serializers.ValidationError("Photo must be 5 MB or smaller.")
        return photo

    def create(self, validated_data):
        lat, lng = validated_data.pop("latitude"), validated_data.pop("longitude")
        return Issue.objects.create(location=Point(lng, lat, srid=4326), **validated_data)

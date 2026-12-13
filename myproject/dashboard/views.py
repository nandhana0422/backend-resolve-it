from django.db.models import Count, Q
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from complaints.models import PENDING_STATUSES, Status
from complaints.serializers import ComplaintSerializer
from complaints.views import complaints_for


class DashboardView(APIView):
    """Same endpoint for both roles; the numbers depend on who is asking."""

    def get(self, request):
        complaints = complaints_for(request.user)
        data = complaints.aggregate(
            total=Count("id"),
            pending=Count("id", filter=Q(status__in=PENDING_STATUSES)),
            in_progress=Count("id", filter=Q(status=Status.IN_PROGRESS)),
            resolved=Count("id", filter=Q(status=Status.RESOLVED)),
            rejected=Count("id", filter=Q(status=Status.REJECTED)),
        )
        data["recent"] = ComplaintSerializer(complaints[:5], many=True).data
        if request.user.is_admin:
            data["total_users"] = User.objects.filter(role=User.Role.USER).count()
        return Response(data)

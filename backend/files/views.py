from django.contrib.admin.views.decorators import staff_member_required
from django.db import models
from django.db.models import Sum
from django.db.models.functions import TruncDate
from django.http import JsonResponse
from django.shortcuts import render

from .models import StoredFile


@staff_member_required
def admin_dashboard(request):
    total_files = StoredFile.objects.count()
    total_size = StoredFile.objects.aggregate(total=Sum('size'))['total'] or 0
    
    files_by_date = (
        StoredFile.objects
        .annotate(date=TruncDate('uploaded_at'))
        .values('date')
        .annotate(count=models.Count('id'), size=Sum('size'))
        .order_by('date')
    )
    
    date_labels = [f['date'].strftime('%Y-%m-%d') for f in files_by_date]
    file_counts = [f['count'] for f in files_by_date]
    file_sizes = [round((f['size'] or 0) / (1024 * 1024), 2) for f in files_by_date]
    
    size_distribution = {
        '0-1MB': StoredFile.objects.filter(size__lt=1024*1024).count(),
        '1-10MB': StoredFile.objects.filter(size__gte=1024*1024, size__lt=10*1024*1024).count(),
        '10-100MB': StoredFile.objects.filter(size__gte=10*1024*1024, size__lt=100*1024*1024).count(),
        '100MB-1GB': StoredFile.objects.filter(size__gte=100*1024*1024, size__lt=1024*1024*1024).count(),
        '>1GB': StoredFile.objects.filter(size__gte=1024*1024*1024).count(),
    }
    
    context = {
        'total_files': total_files,
        'total_size': total_size,
        'total_size_mb': round(total_size / (1024 * 1024), 2),
        'total_size_gb': round(total_size / (1024 * 1024 * 1024), 2),
        'date_labels': date_labels,
        'file_counts': file_counts,
        'file_sizes': file_sizes,
        'size_distribution_labels': list(size_distribution.keys()),
        'size_distribution_values': list(size_distribution.values()),
    }
    
    return render(request, 'admin/dashboard.html', context)

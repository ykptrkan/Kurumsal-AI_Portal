# backoffice/views/dashboard_views.py
import json
from datetime import timedelta
from django.utils import timezone
from django.db.models import Sum, Count
from django.db.models.functions import TruncDate
from django.shortcuts import render
from django.contrib.auth.decorators import user_passes_test

from accounts.models import CustomUser, Department
from chats.models import ChatSession, Message
from support.models import Ticket
from .common_views import is_backoffice_user, is_admin

def token_cost(row, tokens):
    price = row['session__gem__input_price'] if row['sender'] == 'user' else row['session__gem__output_price']
    return tokens * float(price or 0) / 1_000_000


@user_passes_test(is_backoffice_user)
def dashboard(request):
    user_count = CustomUser.objects.count()
    dept_count = Department.objects.count()
    chat_count = ChatSession.objects.count()
    ticket_count = Ticket.objects.count()

    all_messages_agg = Message.objects.filter(sender__in=['user', 'ai']).values('sender',
        'session__gem__input_price', 
        'session__gem__output_price'
    ).annotate(total_tokens=Sum('tokens_used'))

    total_input_tokens = 0
    total_output_tokens = 0
    input_cost_usd = 0.0
    output_cost_usd = 0.0

    for item in all_messages_agg:
        tokens = item['total_tokens'] or 0
        if item['sender'] == 'user':
            total_input_tokens += tokens
            input_cost_usd += token_cost(item, tokens)
        else:
            total_output_tokens += tokens
            output_cost_usd += token_cost(item, tokens)

    total_cost_usd = input_cost_usd + output_cost_usd

    today = timezone.localdate()
    dates = [(today - timedelta(days=i)) for i in range(6, -1, -1)]
    date_labels = [d.strftime("%d %b") for d in dates]
    
    chat_trend_data = []
    cost_trend_data = []
    
    counts = dict(ChatSession.objects.filter(created_at__date__range=(dates[0], today))
                  .annotate(day=TruncDate('created_at')).values('day').annotate(n=Count('pk')).values_list('day', 'n'))
    totals = Message.objects.filter(sender__in=['user', 'ai'], created_at__date__range=(dates[0], today)).annotate(day=TruncDate('created_at')).values(
        'day', 'sender', 'session__gem__input_price', 'session__gem__output_price').annotate(total=Sum('tokens_used'))
    by_day = {}
    for row in totals:
        by_day.setdefault(row['day'], []).append(row)
    for d in dates:
        chat_trend_data.append(counts.get(d, 0))
        daily_msgs = by_day.get(d, [])
        
        daily_cost = 0.0
        for dm in daily_msgs:
            daily_cost += token_cost(dm, dm['total'] or 0)
        cost_trend_data.append(round(daily_cost, 4))

    dept_stats = Message.objects.filter(sender__in=['user', 'ai']).values('sender',
        'session__user__department__name', 'session__gem__input_price', 'session__gem__output_price'
    ).annotate(total_tokens=Sum('tokens_used')).exclude(total_tokens=0)
    
    dept_costs = {}
    for ds in dept_stats:
        d_name = ds['session__user__department__name'] or 'Departmansız'
        cost = token_cost(ds, ds['total_tokens'] or 0)
        dept_costs[d_name] = dept_costs.get(d_name, 0.0) + cost

    sorted_depts = sorted(dept_costs.items(), key=lambda x: x[1], reverse=True)[:5]
    dept_labels = [x[0] for x in sorted_depts]
    dept_cost_data = [round(x[1], 4) for x in sorted_depts]

    gem_stats = Message.objects.filter(sender__in=['user', 'ai']).values('sender',
        'session__gem__name', 'session__gem__input_price', 'session__gem__output_price'
    ).annotate(total_tokens=Sum('tokens_used')).exclude(total_tokens=0)
    
    gem_costs = {}
    for gs in gem_stats:
        g_name = gs['session__gem__name'] or 'Silinmiş Model'
        cost = token_cost(gs, gs['total_tokens'] or 0)
        gem_costs[g_name] = gem_costs.get(g_name, 0.0) + cost

    sorted_gems = sorted(gem_costs.items(), key=lambda x: x[1], reverse=True)[:5]
    gem_labels = [x[0] for x in sorted_gems]
    gem_cost_data = [round(x[1], 4) for x in sorted_gems]

    recent_chats = ChatSession.objects.select_related('user', 'gem').order_by('-created_at')[:5]
    recent_tickets = Ticket.objects.select_related('user').order_by('-created_at')[:5]

    context = {
        'user_count': user_count, 'dept_count': dept_count, 'chat_count': chat_count, 'ticket_count': ticket_count,
        'total_cost_usd': total_cost_usd, 'input_cost_usd': input_cost_usd, 'output_cost_usd': output_cost_usd, 
        'total_input_tokens': total_input_tokens, 'total_output_tokens': total_output_tokens,
        'date_labels': json.dumps(date_labels), 'chat_trend_data': json.dumps(chat_trend_data),
        'cost_trend_data': json.dumps(cost_trend_data), 'dept_labels': json.dumps(dept_labels), 
        'dept_cost_data': json.dumps(dept_cost_data), 'gem_labels': json.dumps(gem_labels), 
        'gem_cost_data': json.dumps(gem_cost_data), 'recent_chats': recent_chats, 
        'recent_tickets': recent_tickets, 'is_admin': is_admin(request.user) 
    }
    return render(request, 'backoffice/dashboard.html', context)
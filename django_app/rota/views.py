import datetime

from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .forms import ClaimForm
from .store import DayTaken, StoreError, open_store

DAYS = 14


@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
def days(request):
    today = timezone.localdate()
    all_days = [today + datetime.timedelta(days=n) for n in range(DAYS)]
    form = ClaimForm(all_days, request.POST or None)
    status = 200
    try:
        if request.method == "POST":
            status = 400
            if form.is_valid():
                day = datetime.date.fromisoformat(form.cleaned_data["day"])
                open_store(request).claim(day, form.cleaned_data["name"])
                return redirect("days")
    except DayTaken:
        form.add_error("day", "Somebody else has this day already.")
        status = 409
    except StoreError:
        form.add_error(None, "Your day was not saved. Please try again.")
        status = 503

    try:
        names = open_store(request).names(all_days[0], all_days[-1])
    except StoreError:
        names, status = None, 503
    rows = None
    if names is not None:
        rows = [(day, names.get(day)) for day in all_days]
        # Offer the free days only. What counts is still the insert, because the page can be old.
        form.offer(day for day in all_days if day not in names)
    return render(request, "rota/days.html", {"form": form, "rows": rows}, status=status)

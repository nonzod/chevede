from uuid import UUID, uuid4

from django import forms
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from chevede.core.chat_results import visible_results
from chevede.core.chat_service import ConversationBusy, ask_question
from chevede.core.models import AnalysisRun, ChatTurn, Conversation, SystemSetting
from chevede.core.search import SearchUnavailable


class QuestionForm(forms.Form):
    question = forms.CharField(label="Domanda", widget=forms.Textarea(attrs={"rows": 3}))
    request_id = forms.UUIDField(widget=forms.HiddenInput)


def minute_label(milliseconds: int | None) -> str:
    if milliseconds is None:
        return "intero video"
    seconds = milliseconds // 1000
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


@login_required
@require_http_methods(["GET", "POST"])
def conversations(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        conversation = Conversation.objects.create(owner=request.user)
        return redirect("conversation", conversation_id=conversation.pk)
    return render(
        request,
        "chat/index.html",
        {
            "conversations": Conversation.objects.filter(owner=request.user),
            "search_available": AnalysisRun.objects.filter(
                published=True, status=AnalysisRun.Status.COMPLETE
            ).exists(),
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def conversation(request: HttpRequest, conversation_id: UUID) -> HttpResponse:
    selected = get_object_or_404(Conversation, pk=conversation_id, owner=request.user)
    pending = selected.turns.filter(status=ChatTurn.Status.PENDING).first()
    form = QuestionForm(
        request.POST if request.method == "POST" else None,
        initial={
            "request_id": pending.request_id if pending else uuid4(),
            "question": pending.question if pending else "",
        },
    )
    maximum = SystemSetting.objects.get(key="chat_question_max_chars").value
    form.fields["question"].widget.attrs["maxlength"] = maximum
    if request.method == "POST" and form.is_valid():
        try:
            ask_question(
                request.user,
                selected.pk,
                form.cleaned_data["question"],
                form.cleaned_data["request_id"],
            )
        except (ValueError, SearchUnavailable, ConversationBusy) as error:
            form.add_error(None, str(error))
        else:
            return redirect("conversation", conversation_id=selected.pk)
    turns = []
    for turn in selected.turns.select_related("run__configuration"):
        results = visible_results(request.user, turn.run_id, turn.results)
        for result in results:
            result["interval"] = minute_label(result["start_ms"])
            if result["end_ms"] is not None:
                result["interval"] += " – " + minute_label(result["end_ms"])
            for evidence in result["evidence"]:
                evidence["minute"] = minute_label(evidence["start_ms"])
        run_sources = (
            turn.run.configuration.payload.get("settings", {})
            .get("analysis_sources", {})
            .get("value")
            if turn.run is not None
            else None
        )
        visual_unavailable = (
            not results
            and run_sources == "speech"
            and bool(turn.plan.get("vincoli"))
            and all(item.get("fonte") == "visivo" for item in turn.plan["vincoli"])
        )
        turns.append(
            {
                "turn": turn,
                "results": results,
                "hidden": bool(turn.results) and not results,
                "visual_unavailable": visual_unavailable,
            }
        )
    return render(
        request,
        "chat/conversation.html",
        {
            "conversation": selected,
            "turns": turns,
            "form": form,
            "pending": pending,
        },
    )

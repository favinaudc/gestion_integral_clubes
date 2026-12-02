from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.urls import reverse, reverse_lazy
from django.views.generic import (
    CreateView,
    DeleteView,
    FormView,
    ListView,
    UpdateView,
)

from apps.customauth.mixins import (
    LoginRequiredMixinConMensaje,
    RolRequeridoMixin,
)

from ..examenes import (
    clubes_administrados_por,
    entrenador_puede_evaluar_fichaje,
    es_admin,
    planillas_gestionables_por,
    resultados_visibles_para,
)
from ..forms import (
    AplicarPlanillaForm,
    ParametroEvaluacionForm,
    PlanillaExamenForm,
    RegistrarMetricasExamenForm,
)
from ..models import (
    AsignacionEntrenador,
    Fichaje,
    MetricaRegistrada,
    ParametroEvaluacion,
    PlanillaExamen,
    ResultadoExamen,
)
from ..mixins import SharedFormMixin


class AdminOClubAdminMixin(LoginRequiredMixinConMensaje):
    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not (
            es_admin(request.user)
            or clubes_administrados_por(request.user).exists()
        ):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)


class PlanillaExamenListView(AdminOClubAdminMixin, ListView):
    model = PlanillaExamen
    template_name = 'clubes/planillaexamen/planillaexamen_list.html'
    context_object_name = 'planillas'

    def get_queryset(self):
        return planillas_gestionables_por(self.request.user).prefetch_related(
            'parametros',
        )


class PlanillaExamenCreateView(
    AdminOClubAdminMixin,
    SharedFormMixin,
    CreateView,
):
    model = PlanillaExamen
    form_class = PlanillaExamenForm
    success_url = reverse_lazy('clubes:listar_planillas_examen')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def form_valid(self, form):
        if es_admin(self.request.user):
            form.instance.club = None
        messages.success(self.request, 'Planilla de examen creada.')
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['titulo'] = 'Crear planilla de examen'
        context['url_volver'] = 'clubes:listar_planillas_examen'
        return context


class PlanillaExamenUpdateView(
    AdminOClubAdminMixin,
    SharedFormMixin,
    UpdateView,
):
    model = PlanillaExamen
    form_class = PlanillaExamenForm
    success_url = reverse_lazy('clubes:listar_planillas_examen')

    def get_queryset(self):
        return planillas_gestionables_por(self.request.user)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['titulo'] = f'Editar planilla de examen {self.object}'
        context['url_volver'] = 'clubes:listar_planillas_examen'
        return context


class PlanillaExamenDeleteView(AdminOClubAdminMixin, DeleteView):
    model = PlanillaExamen
    template_name = 'clubes/planillaexamen/planillaexamen_confirm_delete.html'
    success_url = reverse_lazy('clubes:listar_planillas_examen')

    def get_queryset(self):
        return planillas_gestionables_por(self.request.user).filter(
            resultados__isnull=True,
        ).distinct()


class ParametroEvaluacionListView(AdminOClubAdminMixin, ListView):
    model = ParametroEvaluacion
    template_name = 'clubes/paramevalua/parametro_list.html'
    context_object_name = 'parametros'

    def get_queryset(self):
        return ParametroEvaluacion.objects.filter(
            planilla__in=planillas_gestionables_por(self.request.user),
        ).select_related('planilla')


class ParametroEvaluacionCreateView(
    AdminOClubAdminMixin,
    SharedFormMixin,
    CreateView,
):
    model = ParametroEvaluacion
    form_class = ParametroEvaluacionForm
    success_url = reverse_lazy('clubes:listar_parametros_evaluacion')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def get_initial(self):
        initial = super().get_initial()
        planilla_pk = self.kwargs.get('planilla_pk')
        if planilla_pk:
            initial['planilla'] = get_object_or_404(
                planillas_gestionables_por(self.request.user),
                pk=planilla_pk,
            )
        return initial

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['titulo'] = 'Crear parámetro de evaluación'
        context['url_volver'] = 'clubes:listar_planillas_examen'
        return context


class ParametroEvaluacionUpdateView(
    AdminOClubAdminMixin,
    SharedFormMixin,
    UpdateView,
):
    model = ParametroEvaluacion
    form_class = ParametroEvaluacionForm
    success_url = reverse_lazy('clubes:listar_parametros_evaluacion')

    def get_queryset(self):
        return ParametroEvaluacion.objects.filter(
            planilla__in=planillas_gestionables_por(self.request.user),
        )

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['titulo'] = f'Editar parámetro {self.object}'
        context['url_volver'] = 'clubes:listar_parametros_evaluacion'
        return context


class ParametroEvaluacionDeleteView(AdminOClubAdminMixin, DeleteView):
    model = ParametroEvaluacion
    template_name = 'clubes/paramevalua/parametro_confirm_delete.html'
    success_url = reverse_lazy('clubes:listar_parametros_evaluacion')

    def get_queryset(self):
        return ParametroEvaluacion.objects.filter(
            planilla__in=planillas_gestionables_por(self.request.user),
            metricas_registradas__isnull=True,
        ).distinct()


class ResultadoExamenListView(LoginRequiredMixinConMensaje, ListView):
    model = ResultadoExamen
    template_name = 'clubes/resulexamen/resulexamen_list.html'
    context_object_name = 'resultados'

    def get_queryset(self):
        return resultados_visibles_para(self.request.user)


class MetricaRegistradaListView(LoginRequiredMixinConMensaje, ListView):
    model = MetricaRegistrada
    template_name = 'clubes/metrica/metrica_list.html'
    context_object_name = 'metricas'

    def get_queryset(self):
        return MetricaRegistrada.objects.filter(
            resultado__in=resultados_visibles_para(self.request.user),
        ).select_related('resultado', 'parametro')


class EntrenadorExamenMixin(
    LoginRequiredMixinConMensaje,
    RolRequeridoMixin,
):
    rol_requerido = ['ENTRENADOR']

    def get_fichaje(self):
        if not hasattr(self, '_fichaje'):
            get_object_or_404(
                AsignacionEntrenador,
                entrenador__usuario=self.request.user,
                perfil_club__club_id=self.kwargs['club_pk'],
                disciplina_id=self.kwargs['disciplina_pk'],
                categoria_id=self.kwargs['categoria_pk'],
            )
            self._fichaje = get_object_or_404(
                Fichaje.objects.select_related(
                    'socio__perfil_club',
                    'disciplina',
                    'categoria',
                ),
                pk=self.kwargs['fichaje_pk'],
                socio__perfil_club__club_id=self.kwargs['club_pk'],
                disciplina_id=self.kwargs['disciplina_pk'],
                categoria_id=self.kwargs['categoria_pk'],
                is_active=True,
            )
        return self._fichaje


class AplicarPlanillaView(EntrenadorExamenMixin, FormView):
    form_class = AplicarPlanillaForm
    template_name = 'clubes/form_template.html'

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['fichaje'] = self.get_fichaje()
        return kwargs

    def form_valid(self, form):
        self.resultado = ResultadoExamen.objects.create(
            planilla=form.cleaned_data['planilla'],
            fichaje=self.get_fichaje(),
            fecha_test=form.cleaned_data['fecha_test'],
            observaciones=form.cleaned_data['observaciones'],
        )
        messages.success(
            self.request,
            'Evaluación iniciada. Ahora registra los resultados por parámetro.',
        )
        return super().form_valid(form)

    def get_success_url(self):
        return reverse(
            'entrenador_registrar_metricas',
            kwargs={'resultado_pk': self.resultado.pk},
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({
            'titulo': 'Registrar evaluación física',
            'fichaje': self.get_fichaje(),
            'url_volver': 'entrenador_home',
            'sin_planillas': not context['form'].fields[
                'planilla'
            ].queryset.exists(),
        })
        return context


class RegistrarMetricasExamenView(EntrenadorExamenMixin, FormView):
    form_class = RegistrarMetricasExamenForm
    template_name = 'clubes/form_template.html'

    def get_resultado(self):
        if not hasattr(self, '_resultado'):
            resultado = get_object_or_404(
                ResultadoExamen.objects.select_related(
                    'planilla',
                    'fichaje__socio__perfil_club__perfil',
                    'fichaje__disciplina',
                    'fichaje__categoria',
                ),
                pk=self.kwargs['resultado_pk'],
            )
            if not entrenador_puede_evaluar_fichaje(
                self.request.user,
                resultado.fichaje,
            ):
                raise Http404
            self._resultado = resultado
        return self._resultado

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['resultado'] = self.get_resultado()
        return kwargs

    def form_valid(self, form):
        with transaction.atomic():
            form.save()
        messages.success(self.request, 'Resultados del examen guardados.')
        return super().form_valid(form)

    def get_success_url(self):
        fichaje = self.get_resultado().fichaje
        return reverse(
            'entrenador_fichajes',
            kwargs={
                'club_pk': fichaje.socio.perfil_club.club_id,
                'disciplina_pk': fichaje.disciplina_id,
                'categoria_pk': fichaje.categoria_id,
            },
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({
            'titulo': 'Registrar resultados por parámetro',
            'resultado': self.get_resultado(),
            'fichaje': self.get_resultado().fichaje,
            'url_volver': 'entrenador_home',
        })
        return context

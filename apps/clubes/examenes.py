from django.db.models import Exists, OuterRef, Q

from apps.customauth.models import PerfilClub

from .models import (
    AsignacionEntrenador,
    Club,
    Fichaje,
    PlanillaExamen,
    ResultadoExamen,
)


def es_admin(user):
    return (
        user.get_grupo_activo == 'ADMIN'
        or user.groups.filter(name='ADMIN').exists()
    )


def clubes_administrados_por(user):
    club_ids = PerfilClub.objects.filter(
        perfil__usuario=user,
        grupo_rol__name='CLUB_ADMIN',
    ).values_list('club_id', flat=True)
    return Club.objects.filter(pk__in=club_ids)


def planillas_gestionables_por(user):
    if es_admin(user):
        return PlanillaExamen.objects.all()
    return PlanillaExamen.objects.filter(
        club__in=clubes_administrados_por(user),
    )


def planillas_disponibles_para(fichaje):
    club_id = fichaje.socio.perfil_club.club_id
    return PlanillaExamen.objects.filter(
        Q(club__isnull=True) | Q(club_id=club_id),
        parametros__isnull=False,
    ).distinct()


def entrenador_puede_evaluar_fichaje(user, fichaje):
    return AsignacionEntrenador.objects.filter(
        entrenador__usuario=user,
        perfil_club__club_id=fichaje.socio.perfil_club.club_id,
        disciplina_id=fichaje.disciplina_id,
        categoria_id=fichaje.categoria_id,
    ).exists()


def resultados_visibles_para(user):
    resultados = ResultadoExamen.objects.select_related(
        'planilla',
        'fichaje__socio__perfil_club__perfil',
        'fichaje__disciplina',
        'fichaje__categoria',
    ).prefetch_related('metricas__parametro')
    if es_admin(user):
        return resultados
    clubes = clubes_administrados_por(user)
    if clubes.exists():
        return resultados.filter(
            Q(planilla__club__in=clubes)
            | Q(
                planilla__club__isnull=True,
                fichaje__socio__perfil_club__club__in=clubes,
            ),
        )
    asignaciones = AsignacionEntrenador.objects.filter(
        entrenador__usuario=user,
        perfil_club__club_id=OuterRef(
            'fichaje__socio__perfil_club__club_id',
        ),
        disciplina_id=OuterRef('fichaje__disciplina_id'),
        categoria_id=OuterRef('fichaje__categoria_id'),
    )
    return resultados.annotate(
        tiene_asignacion=Exists(asignaciones),
    ).filter(tiene_asignacion=True)



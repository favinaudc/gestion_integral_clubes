from datetime import date

from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.customauth.models import PerfilClub, Usuario

from ..examenes import resultados_visibles_para
from ..models import (
    AsignacionEntrenador,
    Categoria,
    Club,
    Disciplina,
    Entrenador,
    Fichaje,
    MetricaRegistrada,
    ParametroEvaluacion,
    PlanillaExamen,
    ResultadoExamen,
    Socio,
)


class ExamenFisicoFlowTests(TestCase):
    def setUp(self):
        self.user = Usuario.objects.create_user(
            cuit_cuil='20123456789',
            email='entrenador@example.com',
            password='test-password',
        )
        self.grupo_entrenador, _ = Group.objects.get_or_create(
            name='ENTRENADOR',
        )
        self.user.groups.add(self.grupo_entrenador)
        self.user.grupo_activo = self.grupo_entrenador
        self.user.save(update_fields=['grupo_activo'])
        self.client.force_login(self.user)

        self.club = Club.objects.create(
            nombre='Club A',
            direccion='Calle 1',
            telefono='123456789',
            email='club-a@example.com',
            fecha_fundacion=date(2000, 1, 1),
        )
        self.disciplina = Disciplina.objects.create(
            nombre='Atletismo',
            descripcion='Pruebas de pista.',
        )
        self.club.disciplinas.add(self.disciplina)
        self.categoria = Categoria.objects.create(
            club=self.club,
            nombre='Mayores',
            edad_minima=18,
            edad_maxima=40,
        )
        self.categoria.disciplina.add(self.disciplina)

        self.entrenador = Entrenador.objects.create(
            usuario=self.user,
            experiencia=5,
        )
        self.entrenador.club.add(self.club)
        self.membresia_entrenador = PerfilClub.objects.create(
            perfil=self.user.perfil,
            club=self.club,
            grupo_rol=self.grupo_entrenador,
        )
        AsignacionEntrenador.objects.create(
            entrenador=self.entrenador,
            perfil_club=self.membresia_entrenador,
            disciplina=self.disciplina,
            categoria=self.categoria,
        )

        grupo_socio, _ = Group.objects.get_or_create(name='SOCIO')
        perfil_socio = Usuario.objects.create_user(
            cuit_cuil='20987654321',
            email='socio@example.com',
            password='test-password',
        ).perfil
        perfil_socio.nombre = 'Ana'
        perfil_socio.apellido = 'Deportista'
        perfil_socio.save(update_fields=['nombre', 'apellido'])
        membresia_socio = PerfilClub.objects.create(
            perfil=perfil_socio,
            club=self.club,
            grupo_rol=grupo_socio,
        )
        socio = Socio.objects.create(perfil_club=membresia_socio)
        self.fichaje = Fichaje.objects.create(
            socio=socio,
            disciplina=self.disciplina,
            categoria=self.categoria,
            fecha_fichaje=date(2026, 1, 1),
        )

    def crear_planilla(self, nombre, club=None):
        planilla = PlanillaExamen.objects.create(nombre=nombre, club=club)
        return planilla

    def url_aplicar(self):
        return reverse(
            'entrenador_aplicar_planilla',
            kwargs={
                'club_pk': self.club.pk,
                'disciplina_pk': self.disciplina.pk,
                'categoria_pk': self.categoria.pk,
                'fichaje_pk': self.fichaje.pk,
            },
        )

    def test_trainer_selects_available_template_and_saves_typed_metrics(self):
        planilla_global = self.crear_planilla('Yo-Yo global')
        parametro_vueltas = ParametroEvaluacion.objects.create(
            planilla=planilla_global,
            nombre='Vueltas',
            unidad_medida='vueltas',
            tipo_dato=ParametroEvaluacion.TipoDato.ENTERO,
        )
        parametro_distancia = ParametroEvaluacion.objects.create(
            planilla=planilla_global,
            nombre='Distancia',
            unidad_medida='metros',
            tipo_dato=ParametroEvaluacion.TipoDato.DECIMAL,
        )
        parametro_tiempo = ParametroEvaluacion.objects.create(
            planilla=planilla_global,
            nombre='Tiempo',
            unidad_medida='minutos',
            tipo_dato=ParametroEvaluacion.TipoDato.TIEMPO,
        )
        planilla_del_club = self.crear_planilla('Prueba del Club A', self.club)
        ParametroEvaluacion.objects.create(
            planilla=planilla_del_club,
            nombre='Flexiones',
            unidad_medida='repeticiones',
            tipo_dato=ParametroEvaluacion.TipoDato.ENTERO,
        )
        otro_club = Club.objects.create(
            nombre='Club B',
            direccion='Calle 2',
            telefono='987654321',
            email='club-b@example.com',
            fecha_fundacion=date(2001, 1, 1),
        )
        planilla_ajena = self.crear_planilla('Prueba del Club B', otro_club)
        ParametroEvaluacion.objects.create(
            planilla=planilla_ajena,
            nombre='Abdominales',
            unidad_medida='repeticiones',
            tipo_dato=ParametroEvaluacion.TipoDato.ENTERO,
        )

        response = self.client.get(self.url_aplicar())
        self.assertEqual(response.status_code, 200)
        opciones = response.context['form'].fields['planilla'].queryset
        self.assertCountEqual(
            opciones.values_list('pk', flat=True),
            [planilla_global.pk, planilla_del_club.pk],
        )

        response = self.client.post(
            self.url_aplicar(),
            {
                'planilla': planilla_global.pk,
                'fecha_test': '2026-03-10',
                'observaciones': 'Prueba inicial',
            },
        )
        resultado = ResultadoExamen.objects.get()
        self.assertRedirects(
            response,
            reverse(
                'entrenador_registrar_metricas',
                kwargs={'resultado_pk': resultado.pk},
            ),
        )
        self.assertEqual(resultado.fichaje, self.fichaje)
        self.assertEqual(resultado.planilla, planilla_global)

        response = self.client.get(
            reverse(
                'entrenador_registrar_metricas',
                kwargs={'resultado_pk': resultado.pk},
            ),
        )
        self.assertEqual(response.status_code, 200)
        response = self.client.post(
            reverse(
                'entrenador_registrar_metricas',
                kwargs={'resultado_pk': resultado.pk},
            ),
            {
                f'valor_{parametro_vueltas.pk}': '12',
                f'observaciones_{parametro_vueltas.pk}': '',
                f'valor_{parametro_distancia.pk}': '1500.50',
                f'observaciones_{parametro_distancia.pk}': '',
                f'valor_{parametro_tiempo.pk}': '00:12:30',
                f'observaciones_{parametro_tiempo.pk}': 'Buen ritmo',
            },
        )

        self.assertRedirects(
            response,
            reverse(
                'entrenador_fichajes',
                kwargs={
                    'club_pk': self.club.pk,
                    'disciplina_pk': self.disciplina.pk,
                    'categoria_pk': self.categoria.pk,
                },
            ),
        )
        metricas = {
            metrica.parametro_id: metrica
            for metrica in MetricaRegistrada.objects.filter(resultado=resultado)
        }
        self.assertEqual(metricas[parametro_vueltas.pk].valor_entero, 12)
        self.assertEqual(
            metricas[parametro_distancia.pk].valor_decimal,
            1500.50,
        )
        self.assertEqual(
            metricas[parametro_tiempo.pk].valor_tiempo.total_seconds(),
            750,
        )
        self.assertTrue(
            resultados_visibles_para(self.user).filter(
                pk=resultado.pk,
            ).exists(),
        )
        response = self.client.get(
            reverse('clubes:listar_resultados_examen'),
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Yo-Yo global')
        response = self.client.get(
            reverse('clubes:listar_metricas_registradas'),
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Vueltas')

    def test_trainer_cannot_apply_a_planilla_from_another_club(self):
        club_ajeno = Club.objects.create(
            nombre='Club ajeno',
            direccion='Calle 2',
            telefono='987654321',
            email='otro@example.com',
            fecha_fundacion=date(2001, 1, 1),
        )
        planilla_ajena = self.crear_planilla('Examen ajeno', club_ajeno)
        ParametroEvaluacion.objects.create(
            planilla=planilla_ajena,
            nombre='Flexiones',
            unidad_medida='repeticiones',
            tipo_dato=ParametroEvaluacion.TipoDato.ENTERO,
        )

        response = self.client.post(
            self.url_aplicar(),
            {
                'planilla': planilla_ajena.pk,
                'fecha_test': '2026-03-10',
                'observaciones': '',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'No hay planillas disponibles')
        self.assertFalse(ResultadoExamen.objects.exists())

    def test_same_fichaje_can_repeat_a_planilla(self):
        planilla = self.crear_planilla('Yo-Yo')
        ParametroEvaluacion.objects.create(
            planilla=planilla,
            nombre='Vueltas',
            unidad_medida='vueltas',
            tipo_dato=ParametroEvaluacion.TipoDato.ENTERO,
        )
        datos = {
            'planilla': planilla.pk,
            'fecha_test': '2026-03-10',
            'observaciones': '',
        }

        primera_respuesta = self.client.post(self.url_aplicar(), datos)
        segunda_respuesta = self.client.post(self.url_aplicar(), datos)

        self.assertEqual(primera_respuesta.status_code, 302)
        self.assertEqual(segunda_respuesta.status_code, 302)
        self.assertEqual(ResultadoExamen.objects.count(), 2)

    def test_trainer_cannot_open_results_without_matching_assignment(self):
        planilla = self.crear_planilla('Examen global')
        ParametroEvaluacion.objects.create(
            planilla=planilla,
            nombre='Vueltas',
            unidad_medida='vueltas',
            tipo_dato=ParametroEvaluacion.TipoDato.ENTERO,
        )
        resultado = ResultadoExamen.objects.create(
            planilla=planilla,
            fichaje=self.fichaje,
            fecha_test=date(2026, 3, 10),
        )
        otro_entrenador = Usuario.objects.create_user(
            cuit_cuil='20333333333',
            email='otro-entrenador@example.com',
            password='test-password',
        )
        grupo_entrenador, _ = Group.objects.get_or_create(name='ENTRENADOR')
        otro_entrenador.groups.add(grupo_entrenador)
        otro_entrenador.grupo_activo = grupo_entrenador
        otro_entrenador.save(update_fields=['grupo_activo'])
        self.client.force_login(otro_entrenador)

        response = self.client.get(
            reverse(
                'entrenador_registrar_metricas',
                kwargs={'resultado_pk': resultado.pk},
            ),
        )

        self.assertEqual(response.status_code, 404)

    def test_planilla_creation_is_independent_and_scoped_by_creator_role(self):
        admin_group, _ = Group.objects.get_or_create(name='ADMIN')
        admin = Usuario.objects.create_user(
            cuit_cuil='20111111111',
            email='admin@example.com',
            password='test-password',
        )
        admin.groups.add(admin_group)
        admin.grupo_activo = admin_group
        admin.save(update_fields=['grupo_activo'])
        self.client.force_login(admin)

        response = self.client.post(
            reverse('clubes:crear_planilla_examen'),
            {'nombre': 'Examen global'},
        )

        self.assertEqual(response.status_code, 302)
        global_planilla = PlanillaExamen.objects.get(nombre='Examen global')
        self.assertIsNone(global_planilla.club_id)
        self.assertFalse(ResultadoExamen.objects.exists())
        ParametroEvaluacion.objects.create(
            planilla=global_planilla,
            nombre='Vueltas',
            unidad_medida='vueltas',
            tipo_dato=ParametroEvaluacion.TipoDato.ENTERO,
        )
        response = self.client.get(
            reverse('clubes:listar_planillas_examen'),
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Examen global')
        response = self.client.get(
            reverse(
                'clubes:crear_parametro_planilla_examen',
                kwargs={'planilla_pk': global_planilla.pk},
            ),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context['form'].initial['planilla'],
            global_planilla,
        )

        club_admin_group, _ = Group.objects.get_or_create(name='CLUB_ADMIN')
        club_admin = Usuario.objects.create_user(
            cuit_cuil='20222222222',
            email='club-admin@example.com',
            password='test-password',
        )
        PerfilClub.objects.create(
            perfil=club_admin.perfil,
            club=self.club,
            grupo_rol=club_admin_group,
        )
        self.client.force_login(club_admin)

        response = self.client.post(
            reverse('clubes:crear_planilla_examen'),
            {
                'nombre': 'Examen del club',
                'club': self.club.pk,
            },
        )

        self.assertEqual(response.status_code, 302)
        club_planilla = PlanillaExamen.objects.get(nombre='Examen del club')
        self.assertEqual(club_planilla.club, self.club)
        self.assertFalse(ResultadoExamen.objects.exists())

        otro_club = Club.objects.create(
            nombre='Otro club',
            direccion='Calle 2',
            telefono='987654321',
            email='otro-club@example.com',
            fecha_fundacion=date(2001, 1, 1),
        )
        response = self.client.post(
            reverse('clubes:crear_planilla_examen'),
            {
                'nombre': 'Examen fuera de alcance',
                'club': otro_club.pk,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            PlanillaExamen.objects.filter(
                nombre='Examen fuera de alcance',
            ).exists(),
        )

    def test_metric_requires_one_value_matching_parameter_type(self):
        planilla = self.crear_planilla('Test')
        parametro = ParametroEvaluacion.objects.create(
            planilla=planilla,
            nombre='Vueltas',
            unidad_medida='vueltas',
            tipo_dato=ParametroEvaluacion.TipoDato.ENTERO,
        )
        resultado = ResultadoExamen.objects.create(
            planilla=planilla,
            fichaje=self.fichaje,
            fecha_test=date(2026, 3, 10),
        )

        with self.assertRaises(ValidationError):
            MetricaRegistrada.objects.create(
                resultado=resultado,
                parametro=parametro,
                valor_entero=2,
                valor_decimal=2.5,
            )

        with self.assertRaises(ValidationError):
            MetricaRegistrada.objects.create(
                resultado=resultado,
                parametro=parametro,
                valor_decimal=2.5,
            )

        MetricaRegistrada.objects.create(
            resultado=resultado,
            parametro=parametro,
            valor_entero=2,
        )
        parametro.tipo_dato = ParametroEvaluacion.TipoDato.DECIMAL
        with self.assertRaises(ValidationError):
            parametro.save()


import 'package:flutter/material.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:timezone/data/latest.dart' as tzdata;
import 'package:timezone/timezone.dart' as tz;

import '../navigation/app_navigation.dart';

/// Lembrete diario local: "voce jogou hoje?".
///
/// Nao usa servidor nem push: o proprio aparelho agenda uma notificacao que se
/// repete todos os dias no horario escolhido. O jogador liga/desliga e a
/// escolha fica guardada no dispositivo, junto com o horario.
class NotificationService {
  NotificationService._();

  static final NotificationService instance = NotificationService._();

  static const String _enabledKey = 'challenge_reminder_enabled';
  static const String _hourKey = 'challenge_reminder_hour';
  static const String _minuteKey = 'challenge_reminder_minute';

  /// Identificador fixo: agendar de novo substitui o lembrete anterior.
  static const int _reminderId = 1001;
  static const int _defaultHour = 19;
  static const int _defaultMinute = 0;

  /// Destino ao tocar no lembrete: a aba de Desafios do app.
  static const String _reminderPayload = '/desafios';

  final FlutterLocalNotificationsPlugin _plugin =
      FlutterLocalNotificationsPlugin();
  bool _initialized = false;

  /// Prepara o plugin. Seguro chamar varias vezes.
  Future<void> init() async {
    if (_initialized) return;
    tzdata.initializeTimeZones();
    const AndroidInitializationSettings android = AndroidInitializationSettings(
      '@mipmap/ic_launcher',
    );
    // A permissao e pedida sob demanda (quando o jogador liga o lembrete).
    const DarwinInitializationSettings darwin = DarwinInitializationSettings(
      requestAlertPermission: false,
      requestBadgePermission: false,
      requestSoundPermission: false,
    );
    await _plugin.initialize(
      settings: const InitializationSettings(android: android, iOS: darwin),
      // Toque no lembrete com o app em execucao (primeiro plano/fundo).
      onDidReceiveNotificationResponse: _onNotificationResponse,
    );
    await _handleLaunchFromNotification();
    _initialized = true;
  }

  /// Leva o jogador a aba de Desafios quando ele toca no lembrete.
  void _onNotificationResponse(NotificationResponse response) {
    AppNavigation.open(response.payload);
  }

  /// Se o app foi aberto por um toque no lembrete (estava encerrado), navega
  /// para o destino guardado no payload assim que a interface montar.
  Future<void> _handleLaunchFromNotification() async {
    final NotificationAppLaunchDetails? details =
        await _plugin.getNotificationAppLaunchDetails();
    if (details == null || !details.didNotificationLaunchApp) return;
    final String? payload = details.notificationResponse?.payload;
    AppNavigation.open(payload ?? _reminderPayload);
  }

  /// O lembrete esta ligado pelo jogador?
  Future<bool> isEnabled() async {
    final SharedPreferences prefs = await SharedPreferences.getInstance();
    return prefs.getBool(_enabledKey) ?? false;
  }

  /// Horario configurado do lembrete (padrao 20:00).
  Future<TimeOfDay> reminderTime() async {
    final SharedPreferences prefs = await SharedPreferences.getInstance();
    return TimeOfDay(
      hour: prefs.getInt(_hourKey) ?? _defaultHour,
      minute: prefs.getInt(_minuteKey) ?? _defaultMinute,
    );
  }

  /// Liga o lembrete: pede a permissao do sistema e agenda o horario diario.
  /// Retorna `false` quando o jogador nega a permissao.
  Future<bool> enable({TimeOfDay? time}) async {
    await init();
    if (!await _requestPermission()) return false;

    final TimeOfDay target = time ?? await reminderTime();
    await _schedule(target);

    final SharedPreferences prefs = await SharedPreferences.getInstance();
    await prefs.setBool(_enabledKey, true);
    await prefs.setInt(_hourKey, target.hour);
    await prefs.setInt(_minuteKey, target.minute);
    return true;
  }

  /// Desliga o lembrete e cancela a notificacao agendada.
  Future<void> disable() async {
    await init();
    await _plugin.cancel(id: _reminderId);
    final SharedPreferences prefs = await SharedPreferences.getInstance();
    await prefs.setBool(_enabledKey, false);
  }

  /// Ajusta o horario do lembrete. Se estiver ligado, reagenda na hora.
  Future<void> setTime(TimeOfDay time) async {
    await init();
    final SharedPreferences prefs = await SharedPreferences.getInstance();
    await prefs.setInt(_hourKey, time.hour);
    await prefs.setInt(_minuteKey, time.minute);
    if (await isEnabled()) await _schedule(time);
  }

  /// Re-agenda o lembrete ao abrir o app quando o jogador o deixou ligado.
  ///
  /// Garante o "pelo menos 1 por dia": se o alarme se perdeu (app encerrado,
  /// atualizacao do APK sem o BootReceiver, reinicio do aparelho), re-agenda
  /// assim que o app volta a rodar.
  Future<bool> rescheduleIfEnabled() async {
    await init();
    if (!await isEnabled()) return false;
    await _schedule(await reminderTime());
    return true;
  }

  /// A permissao de notificacao esta concedida no sistema?
  ///
  /// O jogador pode revogar a permissao nos ajustes do aparelho a qualquer
  /// momento. Consultar aqui evita mostrar o lembrete como "ligado" quando ele
  /// nao tem mais como ser entregue. Em plataformas sem permissao explicita
  /// (desktop/testes) retorna `true`.
  Future<bool> hasPermission() async {
    try {
      final AndroidFlutterLocalNotificationsPlugin? android = _plugin
          .resolvePlatformSpecificImplementation<
            AndroidFlutterLocalNotificationsPlugin
          >();
      if (android != null) {
        return await android.areNotificationsEnabled() ?? false;
      }

      final IOSFlutterLocalNotificationsPlugin? ios = _plugin
          .resolvePlatformSpecificImplementation<
            IOSFlutterLocalNotificationsPlugin
          >();
      if (ios != null) {
        final NotificationsEnabledOptions? options = await ios
            .checkPermissions();
        return options?.isEnabled ?? false;
      }
    } catch (_) {
      // Sem como consultar a permissao (ex.: ambiente sem plugin): nao forca
      // o desligamento do lembrete por causa de uma falha de leitura.
      return true;
    }

    return true;
  }

  Future<bool> _requestPermission() async {
    final AndroidFlutterLocalNotificationsPlugin? android = _plugin
        .resolvePlatformSpecificImplementation<
          AndroidFlutterLocalNotificationsPlugin
        >();
    if (android != null) {
      final bool? granted = await android.requestNotificationsPermission();
      return granted ?? false;
    }

    final IOSFlutterLocalNotificationsPlugin? ios = _plugin
        .resolvePlatformSpecificImplementation<
          IOSFlutterLocalNotificationsPlugin
        >();
    if (ios != null) {
      final bool? granted = await ios.requestPermissions(
        alert: true,
        badge: true,
        sound: true,
      );
      return granted ?? false;
    }

    // Plataformas sem permissao explicita (desktop/web): segue em frente.
    return true;
  }

  Future<void> _schedule(TimeOfDay time) async {
    await _plugin.zonedSchedule(
      id: _reminderId,
      title: 'Você jogou hoje?',
      body: 'Registre seu check-in no DetoNOTE e mantenha a sequência.',
      scheduledDate: _nextOccurrence(time),
      notificationDetails: _details(),
      // Inexato evita pedir a permissao de alarme exato (Android 12+).
      androidScheduleMode: AndroidScheduleMode.inexactAllowWhileIdle,
      // Repete todos os dias no mesmo horario.
      matchDateTimeComponents: DateTimeComponents.time,
      // Destino ao tocar: aba de Desafios.
      payload: _reminderPayload,
    );
  }

  /// Proxima ocorrencia do horario informado, no fuso do aparelho.
  tz.TZDateTime _nextOccurrence(TimeOfDay time) {
    final DateTime now = DateTime.now();
    DateTime target = DateTime(
      now.year,
      now.month,
      now.day,
      time.hour,
      time.minute,
    );
    if (!target.isAfter(now)) target = target.add(const Duration(days: 1));
    return tz.TZDateTime.from(target, tz.local);
  }

  NotificationDetails _details() {
    const AndroidNotificationDetails android = AndroidNotificationDetails(
      'detonote_checkin',
      'Lembrete diário',
      channelDescription:
          'Pergunta uma vez por dia se você já jogou e lembra do check-in.',
      importance: Importance.defaultImportance,
      priority: Priority.defaultPriority,
    );
    return const NotificationDetails(
      android: android,
      iOS: DarwinNotificationDetails(),
    );
  }
}

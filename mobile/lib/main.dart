import 'package:flutter/material.dart';

import 'app.dart';
import 'core/notifications/notification_service.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  try {
    await NotificationService.instance.init();
    // Se o jogador deixou o lembrete ligado, re-agenda ao abrir o app para
    // garantir o aviso diario mesmo se o alarme se perdeu.
    await NotificationService.instance.rescheduleIfEnabled();
  } catch (_) {
    // Plataforma sem suporte a notificacoes locais (ex.: web): segue sem elas.
  }
  runApp(const GameHubApp());
}

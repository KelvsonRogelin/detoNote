import 'package:flutter/material.dart';

import 'app.dart';
import 'core/notifications/notification_service.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  try {
    await NotificationService.instance.init();
  } catch (_) {
    // Plataforma sem suporte a notificacoes locais (ex.: web): segue sem elas.
  }
  runApp(const GameHubApp());
}

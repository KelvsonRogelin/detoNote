import 'package:flutter/foundation.dart' show kIsWeb, defaultTargetPlatform, TargetPlatform;

/// Configuracoes do app mobile.
abstract final class AppConfig {
  static const String appName = 'DetoNOTE';

  /// Versao da API consumida.
  static const String apiVersion = 'v1';

  /// Sobrescreva na execucao:
  ///   flutter run --dart-define=GAMEHUB_API_URL=http://192.168.0.10:8000
  static const String _overrideUrl = String.fromEnvironment('GAMEHUB_API_URL');

  /// URL base da API do backend FastAPI.
  ///
  /// - Emulador Android: `10.0.2.2` aponta para o host.
  /// - iOS Simulator / Web / Desktop: `127.0.0.1`.
  /// - Aparelho fisico: use --dart-define com o IP da sua maquina.
  static String get apiBaseUrl {
    if (_overrideUrl.isNotEmpty) return _overrideUrl;
    if (!kIsWeb && defaultTargetPlatform == TargetPlatform.android) {
      return 'http://10.0.2.2:8000';
    }
    return 'http://127.0.0.1:8000';
  }

  /// Resolve URLs de midia relativas ao mesmo servidor da API.
  static String resolveMediaUrl(String value) {
    final Uri? uri = Uri.tryParse(value);
    if (uri == null) return value;
    if (uri.hasScheme) return value;
    return Uri.parse(apiBaseUrl).resolve(value).toString();
  }
}

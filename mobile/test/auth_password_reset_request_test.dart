import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

import 'package:gamehub_mobile/core/network/api_client.dart';
import 'package:gamehub_mobile/core/storage/token_storage.dart';
import 'package:gamehub_mobile/features/auth/data/auth_repository.dart';
import 'package:gamehub_mobile/features/auth/state/auth_controller.dart';

void main() {
  test('solicita redefinição e monta a URL do link devolvido pela API', () async {
    http.Request? received;
    final MockClient httpClient = MockClient((http.Request request) async {
      received = request;
      return http.Response(
        jsonEncode(<String, dynamic>{
          'message':
              'Se o e-mail estiver cadastrado, enviaremos um link para redefinir a senha.',
          'reset_path': '/redefinir-senha?token=abc123',
        }),
        200,
      );
    });
    final ApiClient api = ApiClient(
      httpClient: httpClient,
      baseUrl: 'http://localhost',
    );
    final AuthController auth = AuthController(
      repository: AuthRepository(api),
      storage: TokenStorage(),
    );

    final PasswordResetResult result = await auth.requestPasswordReset(
      email: ' ana@example.com ',
    );
    expect(result.errorMessage, isNull);
    expect(result.resetUrl, 'http://localhost/redefinir-senha?token=abc123');
    expect(received?.method, 'POST');
    expect(received?.url.path, '/api/v1/auth/password/forgot');
    expect(jsonDecode(received!.body), <String, String>{
      'email': 'ana@example.com',
    });
    expect(auth.busy, isFalse);

    auth.dispose();
    api.dispose();
  });

  test('sem reset_path a solicitação não expõe link', () async {
    final MockClient httpClient = MockClient((http.Request request) async {
      return http.Response(
        jsonEncode(<String, dynamic>{
          'message':
              'Se o e-mail estiver cadastrado, enviaremos um link para redefinir a senha.',
          'reset_path': null,
        }),
        200,
      );
    });
    final ApiClient api = ApiClient(
      httpClient: httpClient,
      baseUrl: 'http://localhost',
    );
    final AuthController auth = AuthController(
      repository: AuthRepository(api),
      storage: TokenStorage(),
    );

    final PasswordResetResult result = await auth.requestPasswordReset(
      email: 'ana@example.com',
    );
    expect(result.errorMessage, isNull);
    expect(result.resetUrl, isNull);

    auth.dispose();
    api.dispose();
  });
}

import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

import '../config/app_config.dart';
import 'api_exception.dart';

/// Cliente HTTP unico do app.
///
/// Responsabilidades: montar a URL versionada, anexar o token JWT, tratar
/// timeout/erros e traduzir respostas de erro da API em [ApiException].
class ApiClient {
  ApiClient({http.Client? httpClient, String? baseUrl})
      : _http = httpClient ?? http.Client(),
        baseUrl = baseUrl ?? AppConfig.apiBaseUrl;

  static const Duration _timeout = Duration(seconds: 15);

  final http.Client _http;
  final String baseUrl;

  /// Token JWT atual. `null` quando o usuario nao esta autenticado.
  String? token;

  Uri _uri(String path, [Map<String, dynamic>? query]) {
    final Uri uri = Uri.parse('$baseUrl/api/${AppConfig.apiVersion}$path');
    if (query == null || query.isEmpty) return uri;
    // Normaliza para strings; listas viram parametros repetidos (ex.: multiplas
    // plataformas no catalogo).
    final Map<String, dynamic> normalized = <String, dynamic>{};
    query.forEach((String key, dynamic value) {
      if (value == null) return;
      normalized[key] = value is Iterable
          ? value.map((dynamic item) => '$item').toList(growable: false)
          : '$value';
    });
    return uri.replace(queryParameters: normalized);
  }

  Map<String, String> _headers() {
    final Map<String, String> headers = <String, String>{
      'Accept': 'application/json',
      'Content-Type': 'application/json; charset=utf-8',
    };
    final String? current = token;
    if (current != null && current.isNotEmpty) {
      headers['Authorization'] = 'Bearer $current';
    }
    return headers;
  }

  Future<Map<String, dynamic>> get(String path, {Map<String, dynamic>? query}) {
    return _send(() => _http.get(_uri(path, query), headers: _headers()));
  }

  Future<Map<String, dynamic>> post(String path, {Map<String, dynamic>? body}) {
    return _send(
      () => _http.post(
        _uri(path),
        headers: _headers(),
        body: jsonEncode(body ?? const <String, dynamic>{}),
      ),
    );
  }

  Future<Map<String, dynamic>> patch(String path, {Map<String, dynamic>? body}) {
    return _send(
      () => _http.patch(
        _uri(path),
        headers: _headers(),
        body: jsonEncode(body ?? const <String, dynamic>{}),
      ),
    );
  }

  Future<Map<String, dynamic>> delete(String path) {
    return _send(() => _http.delete(_uri(path), headers: _headers()));
  }

  /// Envia `multipart/form-data` (usado para anexar imagens no suporte).
  ///
  /// O arquivo e opcional: quando [fileBytes] e [filename] vem nulos, apenas os
  /// [fields] sao enviados.
  Future<Map<String, dynamic>> postMultipart(
    String path, {
    Map<String, String> fields = const <String, String>{},
    String fileField = 'attachment',
    List<int>? fileBytes,
    String? filename,
  }) {
    return _send(() async {
      final http.MultipartRequest request = http.MultipartRequest('POST', _uri(path));
      // O `boundary` do multipart e definido pelo proprio http.
      request.headers.addAll(_headers()..remove('Content-Type'));
      request.fields.addAll(fields);
      if (fileBytes != null && filename != null) {
        request.files.add(
          http.MultipartFile.fromBytes(fileField, fileBytes, filename: filename),
        );
      }
      return http.Response.fromStream(await _http.send(request));
    });
  }

  Future<Map<String, dynamic>> _send(Future<http.Response> Function() request) async {
    final http.Response response;
    try {
      response = await request().timeout(_timeout);
    } on TimeoutException {
      throw const ApiException(message: 'O servidor demorou para responder. Tente novamente.');
    } catch (_) {
      throw const ApiException(
        message: 'Não foi possível conectar. Verifique sua internet e se o servidor está no ar.',
      );
    }

    if (response.statusCode >= 200 && response.statusCode < 300) {
      return _decodeBody(response);
    }

    throw ApiException(
      statusCode: response.statusCode,
      message: _extractMessage(response),
    );
  }

  Map<String, dynamic> _decodeBody(http.Response response) {
    if (response.bodyBytes.isEmpty) return const <String, dynamic>{};
    final Object? decoded = jsonDecode(utf8.decode(response.bodyBytes));
    if (decoded is Map<String, dynamic>) return decoded;
    return <String, dynamic>{'data': decoded};
  }

  /// Extrai a mensagem de erro da API (FastAPI devolve `detail` como texto
  /// simples ou como lista de erros de validacao).
  String _extractMessage(http.Response response) {
    try {
      final Object? decoded = jsonDecode(utf8.decode(response.bodyBytes));
      if (decoded is Map<String, dynamic>) {
        final Object? detail = decoded['detail'];
        if (detail is String && detail.isNotEmpty) return detail;
        if (detail is List && detail.isNotEmpty) {
          final Object? first = detail.first;
          if (first is Map && first['msg'] is String) return first['msg'] as String;
        }
      }
    } catch (_) {
      // Resposta sem JSON: cai na mensagem generica abaixo.
    }
    return 'Não foi possível concluir a operação (erro ${response.statusCode}).';
  }

  void dispose() => _http.close();
}

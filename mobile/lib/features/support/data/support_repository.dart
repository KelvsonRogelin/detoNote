import 'dart:typed_data';

import '../../../core/models/support.dart';
import '../../../core/network/api_client.dart';

/// Acesso aos endpoints autenticados de suporte (`/support`).
class SupportRepository {
  SupportRepository(this._api);

  final ApiClient _api;

  /// Chamados do usuario logado, mais recentes primeiro.
  Future<List<SupportTicket>> listMine() async {
    final Map<String, dynamic> json = await _api.get('/support');
    final List<dynamic> raw = json['data'] as List<dynamic>? ?? const <dynamic>[];
    return raw
        .map((dynamic item) => SupportTicket.fromJson(item as Map<String, dynamic>))
        .toList(growable: false);
  }

  /// Abre um chamado, com um anexo de imagem opcional (usado em "Relatar bug").
  Future<SupportTicket> submit({
    required SupportType type,
    required String subject,
    required String message,
    Uint8List? attachment,
    String? attachmentName,
  }) async {
    return SupportTicket.fromJson(
      await _api.postMultipart(
        '/support',
        fields: <String, String>{
          'type': type.value,
          'subject': subject.trim(),
          'message': message.trim(),
        },
        fileBytes: attachment,
        filename: attachmentName,
      ),
    );
  }
}

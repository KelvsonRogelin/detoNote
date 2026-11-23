/// Erro padronizado da camada de rede.
class ApiException implements Exception {
  const ApiException({required this.message, this.statusCode});

  final String message;
  final int? statusCode;

  /// Falha de conexao (sem resposta do servidor).
  bool get isNetworkFailure => statusCode == null;

  bool get isUnauthorized => statusCode == 401;

  @override
  String toString() => 'ApiException(${statusCode ?? 'sem status'}): $message';
}

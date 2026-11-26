/// Link de doacao (LivePix) devolvido pela API em `GET /donations`.
///
/// O destino fica no servidor: trocar `DONATION_URL` no backend reflete no
/// portal e no app sem precisar publicar uma nova versao.
class Donation {
  const Donation({required this.url, required this.widgetUrl});

  /// Link publico de doacao (ex.: https://livepix.gg/detonote).
  final String url;

  /// Widget de embed do LivePix (usado no portal web).
  final String widgetUrl;

  factory Donation.fromJson(Map<String, dynamic> json) {
    return Donation(
      url: json['url'] as String? ?? '',
      widgetUrl: json['widget_url'] as String? ?? '',
    );
  }
}

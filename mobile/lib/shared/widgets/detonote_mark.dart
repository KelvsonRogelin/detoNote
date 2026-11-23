import 'package:flutter/material.dart';

/// Marca do DetoNOTE (logo oficial).
///
/// Exibida na tela de login e no splash. A imagem mantem a proporcao
/// original, entao basta informar a largura desejada (a altura acompanha).
class DetoNoteMark extends StatelessWidget {
  const DetoNoteMark({super.key, this.width = 180});

  /// Largura do logo em pixels logicos.
  final double width;

  @override
  Widget build(BuildContext context) {
    return Image.asset(
      'assets/images/detonote_logo.png',
      width: width,
      fit: BoxFit.contain,
      filterQuality: FilterQuality.high,
      semanticLabel: 'DetoNOTE',
    );
  }
}

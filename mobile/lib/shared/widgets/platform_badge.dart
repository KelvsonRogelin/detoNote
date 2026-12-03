import 'package:flutter/material.dart';

import '../../core/theme/app_theme.dart';
import '../../core/theme/gh_shape.dart';

/// Selo do console da oferta (ex.: "PLAYSTATION 5", "NINTENDO SWITCH 2").
///
/// Deixa explicito qual plataforma esta sendo vendida em cada link de
/// afiliado, tanto no detalhe do jogo quanto na folha da biblioteca.
class PlatformBadge extends StatelessWidget {
  const PlatformBadge({super.key, required this.name});

  final String name;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: ShapeDecoration(
        color: AppColors.brand.withValues(alpha: 0.16),
        shape: GhShapes.small(border: AppColors.brand.withValues(alpha: 0.5)),
      ),
      child: Text(
        name.toUpperCase(),
        maxLines: 1,
        overflow: TextOverflow.ellipsis,
        style: GhFonts.labelStyle(
          color: AppColors.brandSoft,
          size: 9,
          spacing: 0.8,
          weight: FontWeight.w700,
        ),
      ),
    );
  }
}

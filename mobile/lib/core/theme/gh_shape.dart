import 'dart:ui' show lerpDouble;

import 'package:flutter/material.dart';

/// Caminho de um retangulo com dois cantos opostos cortados em diagonal
/// (superior direito e inferior esquerdo), como um painel de interface de jogo.
Path chamferPath(Rect r, double cut) {
  final double c = cut.clamp(0.0, r.shortestSide / 2);
  return Path()
    ..moveTo(r.left, r.top)
    ..lineTo(r.right - c, r.top)
    ..lineTo(r.right, r.top + c)
    ..lineTo(r.right, r.bottom)
    ..lineTo(r.left + c, r.bottom)
    ..lineTo(r.left, r.bottom - c)
    ..close();
}

/// Borda "chanfrada" da marca DetoNOTE.
///
/// Na direcao visual "HUD de Console" os cantos nao sao arredondados: dois
/// cantos opostos (superior direito e inferior esquerdo) sao cortados em
/// diagonal. O [side] desenha a borda seguindo o recorte e o [cut] controla o
/// tamanho do corte.
///
/// E um [OutlinedBorder] porque e esse o tipo aceito por botoes, chips e
/// afins do Material.
@immutable
class ChamferOutlinedBorder extends OutlinedBorder {
  const ChamferOutlinedBorder({
    super.side,
    this.cut = GhShapes.cutSmall,
  });

  /// Tamanho do corte diagonal, em pixels.
  final double cut;

  @override
  EdgeInsetsGeometry get dimensions => EdgeInsets.all(side.width);

  @override
  Path getInnerPath(Rect rect, {TextDirection? textDirection}) =>
      chamferPath(rect.deflate(side.width), cut);

  @override
  Path getOuterPath(Rect rect, {TextDirection? textDirection}) =>
      chamferPath(rect, cut);

  @override
  void paint(Canvas canvas, Rect rect, {TextDirection? textDirection}) {
    if (side.style == BorderStyle.none || side.width <= 0) return;
    canvas.drawPath(
      chamferPath(rect.deflate(side.width / 2), cut),
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = side.width
        ..color = side.color,
    );
  }

  @override
  ChamferOutlinedBorder copyWith({BorderSide? side, double? cut}) =>
      ChamferOutlinedBorder(side: side ?? this.side, cut: cut ?? this.cut);

  @override
  ChamferOutlinedBorder scale(double t) =>
      ChamferOutlinedBorder(side: side.scale(t), cut: cut * t);

  @override
  ShapeBorder? lerpFrom(ShapeBorder? a, double t) {
    if (a is ChamferOutlinedBorder) {
      return ChamferOutlinedBorder(
        cut: lerpDouble(a.cut, cut, t)!,
        side: BorderSide.lerp(a.side, side, t),
      );
    }
    return super.lerpFrom(a, t);
  }

  @override
  ShapeBorder? lerpTo(ShapeBorder? b, double t) {
    if (b is ChamferOutlinedBorder) {
      return ChamferOutlinedBorder(
        cut: lerpDouble(cut, b.cut, t)!,
        side: BorderSide.lerp(side, b.side, t),
      );
    }
    return super.lerpTo(b, t);
  }

  @override
  bool operator ==(Object other) =>
      other is ChamferOutlinedBorder && other.cut == cut && other.side == side;

  @override
  int get hashCode => Object.hash(cut, side);
}

/// Variante de [InputBorder] com o recorte chanfrado.
///
/// Os campos de texto do Material exigem um [InputBorder] (nao um
/// [ShapeBorder] generico), por isso a geometria da marca aparece aqui em
/// separado.
@immutable
class ChamferInputBorder extends InputBorder {
  const ChamferInputBorder({
    super.borderSide,
    this.cut = GhShapes.cutSmall,
  });

  /// Tamanho do corte diagonal, em pixels.
  final double cut;

  @override
  bool get isOutline => false;

  @override
  ChamferInputBorder copyWith({BorderSide? borderSide, double? cut}) =>
      ChamferInputBorder(
        borderSide: borderSide ?? this.borderSide,
        cut: cut ?? this.cut,
      );

  @override
  EdgeInsetsGeometry get dimensions => EdgeInsets.all(borderSide.width);

  @override
  Path getInnerPath(Rect rect, {TextDirection? textDirection}) =>
      chamferPath(rect.deflate(borderSide.width), cut);

  @override
  Path getOuterPath(Rect rect, {TextDirection? textDirection}) =>
      chamferPath(rect, cut);

  @override
  void paint(
    Canvas canvas,
    Rect rect, {
    double? gapStart,
    double gapExtent = 0,
    double gapPercentage = 0,
    TextDirection? textDirection,
  }) {
    if (borderSide.style == BorderStyle.none || borderSide.width <= 0) return;
    canvas.drawPath(
      chamferPath(rect.deflate(borderSide.width / 2), cut),
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = borderSide.width
        ..color = borderSide.color,
    );
  }

  @override
  ChamferInputBorder scale(double t) => ChamferInputBorder(
        borderSide: borderSide.scale(t),
        cut: cut * t,
      );

  @override
  bool operator ==(Object other) =>
      other is ChamferInputBorder &&
      other.borderSide == borderSide &&
      other.cut == cut;

  @override
  int get hashCode => Object.hash(borderSide, cut);
}

/// Medidas padrao dos recortes, para manter a geometria coerente no app.
abstract final class GhShapes {
  /// Cantos de cartoes, folhas e blocos grandes.
  static const double cut = 14;

  /// Cantos de botoes, chips e selos.
  static const double cutSmall = 9;

  /// Cartao com recorte e borda opcional.
  static OutlinedBorder card({Color? border}) =>
      ChamferOutlinedBorder(cut: cut, side: _side(border));

  /// Botao/selo com recorte menor.
  static OutlinedBorder small({Color? border}) =>
      ChamferOutlinedBorder(cut: cutSmall, side: _side(border));

  /// Campo de texto com recorte menor.
  static InputBorder field({required Color border, double width = 1}) =>
      ChamferInputBorder(borderSide: BorderSide(color: border, width: width));

  static BorderSide _side(Color? color) =>
      color == null ? BorderSide.none : BorderSide(color: color);
}

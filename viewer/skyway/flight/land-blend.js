import {CustomBlending,OneFactor,OneMinusSrcAlphaFactor,SrcAlphaFactor} from 'three'

// These passes stay in the opaque queue, after the sky but ahead of the
// glass. Their unpremultiplied colours fade into the sky. Alpha itself
// must use A + (1 - A) * destination, or the page shows through the sky.
export const landBlend={
  blending:CustomBlending,blendSrc:SrcAlphaFactor,blendDst:OneMinusSrcAlphaFactor,
  blendSrcAlpha:OneFactor,blendDstAlpha:OneMinusSrcAlphaFactor
}

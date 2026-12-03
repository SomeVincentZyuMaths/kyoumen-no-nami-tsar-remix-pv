#version 330
#include "world.glsl"
in vec3 point,normal,center,bary,mask;
in float face;
in vec4 place,angles,dims;
uniform vec2 res;
uniform float horizon,reflectionPass;
out vec3 local,W,BC;
flat out vec3 N,edges;
flat out mat3 normalMat;
flat out float mirrored,seed,id,explosion,sizeHint;
mat3 Rx(float a){float c=cos(a),s=sin(a);return mat3(1,0,0,0,c,s,0,-s,c);}
mat3 Ry(float a){float c=cos(a),s=sin(a);return mat3(c,0,-s,0,1,0,s,0,c);}
mat3 Rz(float a){float c=cos(a),s=sin(a);return mat3(c,s,0,-s,c,0,0,0,1);}
void main(){
    mat3 r=Rz(angles.z)*Ry(angles.y)*Rx(angles.x);
    W=place.xyz+r*((point+center*angles.w)*dims.xyz);normalMat=r*mat3(1./dims.x,0,0,0,1./dims.y,0,0,0,1./dims.z);
    N=normalize(normalMat*normal);local=point;BC=bary;edges=mask;id=face;seed=place.w;
    mirrored=reflectionPass+dims.w;explosion=angles.w;sizeHint=max(dims.x,dims.y);
    vec3 image=W;if(mirrored>.5)image.y=-image.y;
    gl_Position=projectWorld(image,res.x/res.y,horizon);
}

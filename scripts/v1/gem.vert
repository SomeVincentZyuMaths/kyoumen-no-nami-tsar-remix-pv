#version 330
in vec3 point, normal, center, bary, mask;
in float face;
in vec4 place, angles, dims;
uniform vec2 res;
uniform float t,horizon;
out vec3 local, W, BC;
flat out vec3 N, edges;
flat out mat3 normalMat;
flat out float mirrored, seed, id, explosion, sizeHint;
mat3 Rx(float a){float c=cos(a),s=sin(a);return mat3(1,0,0, 0,c,s, 0,-s,c);}
mat3 Ry(float a){float c=cos(a),s=sin(a);return mat3(c,0,-s,0,1,0,s,0,c);}
mat3 Rz(float a){float c=cos(a),s=sin(a);return mat3(c,s,0,-s,c,0,0,0,1);}
void main(){
    id=face; seed=place.w; mirrored=dims.w; explosion=angles.w; sizeHint=max(dims.x,dims.y);
    mat3 rot=Rz(angles.z)*Ry(angles.y)*Rx(angles.x);
    vec3 lever=normalize(normal+.52*center+.0001);
    mat3 split=Ry(explosion*.54*sin(face*4.17))*Rx(explosion*.74*cos(face*1.31));
    vec3 piece=center+split*(point-center)+lever*explosion*(.56+.39*fract(face*.618+seed));
    normalMat=rot*mat3(1./dims.x,0.,0.,0.,1./dims.y,0.,0.,0.,1./dims.z);
    N=normalize(normalMat*split*normal);
    vec3 rel=rot*(piece*dims.xyz); float lens=1./max(.52,1.-rel.z*.23);
    W=vec3(place.xy+rel.xy*lens,place.z+rel.z);
    if(mirrored>.5){ W.y=2.*horizon-W.y; W.x+=.013*sin(W.y*51.+t*1.45)+.006*sin(W.y*113.-t); }
    gl_Position=vec4(W.x/(res.x/res.y),W.y,clamp(-W.z*.25,-.98,.98),1.);
    local=point; BC=bary; edges=mask;
}

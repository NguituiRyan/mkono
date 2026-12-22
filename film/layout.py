# Crops the Meshy viewer pictures for the pairs, and lays the phone screenshots side by side. python film/layout.py
from PIL import Image, ImageDraw
import os; R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); M=R+'/media/'; os.makedirs(M+'pairs',exist_ok=True); os.makedirs(M+'images',exist_ok=True)
for n,(f,b) in {'arm':('03-arm-textured',(10,120,853,665)),'chair':('07-wheelchair-textured',(10,70,853,790)),'kettle':('06-kettle-textured',(10,70,853,790)),'shosho':('08-shosho-textured',(10,70,853,790)),'baraka':('09-baraka-textured',(10,70,853,790))}.items(): Image.open(f'{M}workflow/{f}.jpg').convert('RGB').crop(b).save(f'{M}pairs/{n}-in-meshy.jpg',quality=95)
os.makedirs(R+'/film/made',exist_ok=True) # the comparison scene: the model alone, with the viewer's two info boxes painted out
for n,(f,b) in {'arm':('03-arm-textured',(300,180,563,660)),'chair':('07-wheelchair-textured',(250,205,612,665)),'kettle':('06-kettle-textured',(200,205,665,665)),'shosho':('08-shosho-textured',(275,205,587,665)),'baraka':('09-baraka-textured',(275,205,587,665))}.items():
    im=Image.open(f'{M}workflow/{f}.jpg').convert('RGB')
    ImageDraw.Draw(im).rectangle((20,136,318,264),fill=im.getpixel((330,215)))
    im=im.crop(b); im.resize((im.width*2,im.height*2),Image.LANCZOS).save(f'{R}/film/made/m-{n}.jpg',quality=93)
    Image.open(f'{R}/blender/ref/{n}_meshy_input.png').convert('RGB').save(f'{R}/film/made/b-{n}.jpg',quality=93)
P=[f'{M}phone/{n}.jpg' for n in ('1-setup','2-practice','3-test','4-tea')]
if all(map(os.path.exists,P)):
    W,H=2560,1440; o=Image.new('RGB',(W,H),(23,64,154)); h=1260; g=60; ims=[Image.open(p).convert('RGB') for p in P]; w=int(ims[0].width*h/ims[0].height); x=(W-(w*4+g*3))//2
    for im in ims:
        im=im.resize((w,h),Image.LANCZOS); m=Image.new('L',(w*2,h*2),0); ImageDraw.Draw(m).rounded_rectangle((0,0,w*2-1,h*2-1),88,fill=255); ImageDraw.Draw(o).rounded_rectangle((x-12,78,x+w+12,102+h),56,fill=(20,33,61)); o.paste(im,(x,90),m.resize((w,h),Image.LANCZOS)); x+=w+g
    o.save(M+'images/08-on-a-phone.jpg',quality=94)
print(sorted(os.listdir(M+'pairs')),sorted(os.listdir(M+'images')))

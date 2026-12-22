# python film/sheet.py <out.jpg> <cols> <file...>   a contact sheet to look at
import sys; from PIL import Image
o,c,f=sys.argv[1],int(sys.argv[2]),sys.argv[3:]; a=[Image.open(x).convert('RGB') for x in f]; w=1920//c; h=int(w*a[0].height/a[0].width); r=-(-len(a)//c); s=Image.new('RGB',(w*c,h*r))
for i,x in enumerate(a): s.paste(x.resize((w,h),Image.LANCZOS),((i%c)*w,(i//c)*h))
s.save(o,quality=90)

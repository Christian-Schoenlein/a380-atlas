"""DXF header, standard tables, dimension style and layer map for offline use.

ezdxf creates a complete empty metric drawing. The offline exporter inserts
LINE entities directly into model space. Markers in the template become
extents and a fitted plan view at the time the section is selected.
"""
import io,re,unicodedata
import ezdxf

def template(groups):
    ezdxf.options.write_fixed_meta_data_for_testing=True
    doc=ezdxf.new('R2010',units=ezdxf.units.MM)
    doc.header['$MEASUREMENT']=1
    doc.header['$LUNITS']=2
    doc.header['$LUPREC']=2
    doc.appids.add('A380_ATLAS')
    layers=[]
    colours=[152,141,32,93,163,14,181,64]
    for index,(name,family) in enumerate(groups,1):
        token=unicodedata.normalize('NFKD',name).encode('ascii','ignore').decode()
        token=f'{index:02d}_'+re.sub('[^0-9A-Za-z]+','_',token).strip('_')
        doc.layers.add(token,color=colours[family])
        layers.append(token)
    doc.set_modelspace_vport(height=5111111.25,center=(4111111.125,3111111.125))
    doc.modelspace().dxf.extmin=(-2222222.25,2222222.25,0)
    doc.modelspace().dxf.extmax=(3333333.25,3333334.25,0)
    stream=io.StringIO()
    doc.write(stream,fmt='asc')
    head,tail=stream.getvalue().split('  2\nENTITIES\n')
    head+='  2\nENTITIES\n'
    head=re.sub(r'(\$HANDSEED\n  5\n)[0-9A-F]+\n',r'\g<1>__seed__\n',head)
    for code,n in [('lox','-2222222.25'),('loy','2222222.25'),('hix','3333333.25'),
                   ('hiy','3333334.25'),('cx','4111111.125'),('cy','3111111.125'),('zoom','5111111.25')]:
        assert head.count('\n'+n+'\n')==1,(code,n)
        head=head.replace('\n'+n+'\n','\n__'+code+'__\n')
    assert '__seed__'in head and 'ENDSEC'in tail
    return dict(layers=layers,prefix=head,suffix=tail,owner=doc.modelspace().block_record_handle)

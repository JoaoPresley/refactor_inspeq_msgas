AÇÕES DE MP
---
### LISTA DE APIS PARA AÇÃO DE MP

> Projection: _https://ifs10pro.msgas.com.br:48080/main/ifsapplications/projection/v1/PmActionsHandling.svc_
> > **GET** _/PmActionSet_
> >
> > Obter lista das ações de MP
> 
> > **POST** _/PmActionSet_
> > 
> > Adicionar entidade na ação de mp: 
> > > *example*
> > >
> > > Payload:
> > > {
      "PmRevision": "It is a Text",
      "MchCode": "It is a Text",
      "MchCodeContract": "It is a Text",
      "Signature": "It is a Text",
      "OrgContract": "It is a Text",
      "OrgCode": "It is a Text",
      "PmPerformedDateBased": "No",
      "RevisionControl": true,
      "ConnectionType": "Equipment",
      "SchedMaintWin": true,
      "PmMerge": false
> > > }
> 
> > **PATCH**
> > https://ifs10pro.msgas.com.br:48080/main/ifsapplications/projection/v1/PmActionHandling.svc/PmActionSet(PmNo={PmNo},PmRevision='{PmRevision}')
> > Necessário e-tag
> 
> Projection para manipular conteudos das ações de MP
> _https://ifs10pro.msgas.com.br:48080/main/ifsapplications/projection/v1/PmActionHandling.svc_
> > **GET** _/PmRoleDependenciesSet_
> > Para obter a lista de operações da MP
>
> > **POST** _PmActionSet(PmNo={PmNo},PmRevision='{PmRevision}')/PmActionRoleArray_
> > Para criar nova operação
> >
> > > _example_:
> > > {
  "PmNo": 1,
  "PmRevision": "It is a Text",
> > > }
>
> > PATCH atualizar operação de MP já existente, Necessário usar E-tag no header
> > https://ifs10pro.msgas.com.br:48080/main/ifsapplications/projection/v1/PmActionHandling.svc/PmActionSet(PmNo={PmNo},PmRevision='{PmRevision}')/PmActionRoleArray(PmNo='{PmNo}',PmRevision='{PmRevision}',RowNo='{RowNo}')
> > 
> > _Required_:
> > > PmNo, PmRevision, RowNo
> > > 
> > _Optional_:
> > > "Description": "It is a Text",
"Duration": 1,
"Remark": "It is a Text",
"OrgContract": "It is a Text",
"OrgCode": "It is a Text",
"JobId": 1,
"StdRowNo": 1,
"Company": "It is a Text",
"TeamContract": "It is a Text",
"TeamId": "It is a Text",
"OpStatusId": "It is a Text",
"WorkStageId": "It is a Text",
"ObjectId": "It is a Text",
"ObjectSite": "It is a Text"

> Manipular calendário da MP
> > **GET** obter os dados dos calendários das MPs
> > https://ifs10pro.msgas.com.br:48080/main/ifsapplications/projection/v1/PmActionHandling.svc/Reference_PmActionCalendarPlan
> >
> > Filtro para obter as ação com OS aberta e não programadas
> > > ?$filter=PmNo eq {PmNo} and WoStatus eq 'WorkRequest'
> >
> > **POST** Cancelar serviço relacionado (OS vinculada à linha do calendário)
> > > https://ifs10pro.msgas.com.br:48080/main/ifsapplications/projection/v1/PmActionHandling.svc/PmActionSet(PmNo={PmNo},PmRevision='{PmRevision}')/PmActionCalendarPlanArray(PmNo={PmNo},PmRevision='{PmRevision}',SeqNo={SeqNo})/IfsApp.PmActionHandling.PmActionCalendarPlan_CancelWo
> > >
> > > Payload:
> > > ```json
> > > {
> > >   "WoNo": 35621,
> > >   "CancelTaskCause": "ERRO_CAD",
> > >   "CancelletionCmnt": "Refatoração"
> > > }
> > > ```
> > >
> > > *Consulta de causas válidas para OS:*
> > > `GET PmActionHandling.svc/Reference_CancelTaskCause?$filter=WorkOrder eq true`
---
### Método
1. Lista todas as ações de MP que são inspeqs.
      Os ID roteiro deles começam com PEQ
2. Atualiza eles para o novo padrão
3. Atualiza as operações
4. Caso tenha OS relacionada remove para que seja possível gerar nova OS
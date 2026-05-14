from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from APP.Utils.Config.SecurityConfig import getCurrentUser
from APP.CMS_BASICS.Course.CourseRepository import CourseRepository
from APP.Utils.Database.DatabaseConfig import getDbSession
from APP.Utils.Security.AuthorizationService import AuthorizationService
from APP.CMS_BASICS.Subject.SubjectDTO import SubjectDTO, SubjectWriteRequest
from APP.CMS_BASICS.Subject.SubjectRepository import SubjectRepository
from APP.CMS_BASICS.Subject.SubjectService import SubjectService

router = APIRouter(prefix="/api/subjects", tags=["subjects"], dependencies=[Depends(getCurrentUser)])


def getSubjectService(session: Session = Depends(getDbSession)) -> SubjectService:
    return SubjectService(session, SubjectRepository(session), CourseRepository(session))


def getAuthorizationService(session: Session = Depends(getDbSession)) -> AuthorizationService:
    return AuthorizationService(session)


@router.get("", response_model=list[SubjectDTO])
def getSubjects(
    courseCode: str | None = Query(default=None),
    currentUser=Depends(getCurrentUser),
    subjectService: SubjectService = Depends(getSubjectService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> list[SubjectDTO]:
    subjects = subjectService.getAllSubjects(courseCode)
    if authorizationService.isAdminOrStaff(currentUser):
        return subjects
    return [
        subject
        for subject in subjects
        if subjectService.findSubject(subject.subjectId) is not None
        and authorizationService.canAccessSubject(currentUser, subjectService.findSubject(subject.subjectId))
    ]


@router.get("/{subjectId}", response_model=SubjectDTO)
def getSubject(
    subjectId: int,
    currentUser=Depends(getCurrentUser),
    subjectService: SubjectService = Depends(getSubjectService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> SubjectDTO:
    subject = subjectService.findSubject(subjectId)
    authorizationService.ensureSubjectAccess(currentUser, subject)
    return subjectService.toDto(subject)


@router.post("", response_model=SubjectDTO, status_code=status.HTTP_201_CREATED)
def createSubject(
    request: SubjectWriteRequest,
    currentUser=Depends(getCurrentUser),
    subjectService: SubjectService = Depends(getSubjectService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> SubjectDTO:
    authorizationService.ensureAdminOrStaff(currentUser, "Only staff or admins can create subjects")
    return subjectService.createSubject(request)


@router.put("/{subjectId}", response_model=SubjectDTO)
def updateSubject(
    subjectId: int,
    request: SubjectWriteRequest,
    currentUser=Depends(getCurrentUser),
    subjectService: SubjectService = Depends(getSubjectService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> SubjectDTO:
    authorizationService.ensureAdminOrStaff(currentUser, "Only staff or admins can update subjects")
    return subjectService.updateSubject(subjectId, request)


@router.delete("/{subjectId}", status_code=status.HTTP_204_NO_CONTENT)
def deleteSubject(
    subjectId: int,
    currentUser=Depends(getCurrentUser),
    subjectService: SubjectService = Depends(getSubjectService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> Response:
    authorizationService.ensureAdminOrStaff(currentUser, "Only staff or admins can delete subjects")
    subjectService.deleteSubject(subjectId)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
